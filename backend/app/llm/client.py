"""Groq client (OpenAI-compatible SDK) with backoff, cache, concurrency limit and fallback (PRD 9.2).

Every call site passes a ``mock`` callable that returns a deterministic answer.
It is used when MOCK_LLM=true, when no API key is configured, and as the
graceful-degradation path when every provider fails — so the app always
answers, from scheme data, even without an LLM.
"""
from __future__ import annotations

import asyncio
import logging
import random
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

from app.config import Settings, get_settings
from app.llm.cache import ResponseCache
from app.llm.router import model_for

log = logging.getLogger(__name__)

RETRYABLE_STATUS = {408, 409, 429, 500, 502, 503, 504}


class LLMUnavailable(RuntimeError):
    """Raised when no provider could answer."""


@dataclass
class LLMStats:
    calls: int = 0
    cache_hits: int = 0
    retries: int = 0
    failures: int = 0
    fallback_used: int = 0
    mock_calls: int = 0
    by_task: dict[str, int] = field(default_factory=dict)


class LLMClient:
    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        s = self.settings
        self.cache = ResponseCache(s.cache_path, s.llm_cache_ttl_hours, enabled=s.llm_cache and not s.mock_llm)
        self.sem = asyncio.Semaphore(max(1, s.llm_concurrency))
        self.stats = LLMStats()
        self._primary = None
        self._fallback = None
        if not s.mock_llm and s.groq_api_key:
            from openai import AsyncOpenAI
            self._primary = AsyncOpenAI(api_key=s.groq_api_key, base_url=s.groq_base_url, timeout=s.llm_timeout_seconds, max_retries=0)
        if not s.mock_llm and s.fallback_api_key and s.fallback_base_url:
            from openai import AsyncOpenAI
            self._fallback = AsyncOpenAI(api_key=s.fallback_api_key, base_url=s.fallback_base_url, timeout=s.llm_timeout_seconds, max_retries=0)

    @property
    def is_mock(self) -> bool:
        return self._primary is None and self._fallback is None

    # ------------------------------------------------------------------ chat
    async def complete(self, task: str, messages: list[dict[str, Any]], mock: Callable[[], str],
                       json_mode: bool = False, temperature: float = 0.1, max_tokens: int = 600, use_cache: bool = True) -> str:
        """Return the model's text for ``messages``; uses ``mock()`` in mock mode or if all providers fail.

        ``use_cache=False`` is used when regenerating after a guardrail failure, so the
        same rejected answer is not simply served again from the cache.
        """
        self.stats.calls += 1
        self.stats.by_task[task] = self.stats.by_task.get(task, 0) + 1
        if self.is_mock:
            self.stats.mock_calls += 1
            return mock()
        providers = [(self._primary, False), (self._fallback, True)]
        for client, is_fallback in providers:
            if client is None:
                continue
            model = model_for(task, self.settings, fallback=is_fallback)
            key = ResponseCache.make_key(model, messages, json_mode)
            cached = self.cache.get(key) if use_cache else None
            if cached is not None:
                self.stats.cache_hits += 1
                return cached
            try:
                text = await self._call_with_backoff(client, model, messages, json_mode, temperature, max_tokens)
                if is_fallback:
                    self.stats.fallback_used += 1
                self.cache.set(key, text)
                return text
            except LLMUnavailable as exc:
                log.warning("LLM provider failed for task %s (fallback=%s): %s", task, is_fallback, exc)
        self.stats.failures += 1
        log.warning("All LLM providers failed for task %s; using deterministic fallback", task)
        return mock()

    async def _call_with_backoff(self, client: Any, model: str, messages: list[dict[str, Any]], json_mode: bool,
                                 temperature: float, max_tokens: int) -> str:
        from openai import APIConnectionError, APIStatusError, APITimeoutError

        retries = self.settings.llm_max_retries
        last: Optional[Exception] = None
        for attempt in range(retries + 1):
            try:
                async with self.sem:
                    kwargs = self._request_kwargs(model, messages, json_mode, temperature, max_tokens)
                    resp = await client.chat.completions.create(**kwargs)
                return _strip_reasoning(resp.choices[0].message.content or "")
            except (APITimeoutError, APIConnectionError) as exc:
                last = exc
            except APIStatusError as exc:
                last = exc
                if exc.status_code not in RETRYABLE_STATUS:
                    break
            if attempt < retries:
                self.stats.retries += 1
                await asyncio.sleep(self._delay(attempt, last))
        raise LLMUnavailable(str(last))

    def _is_reasoning_model(self, model: str) -> bool:
        prefixes = [p.strip() for p in self.settings.llm_reasoning_model_prefixes.split(",") if p.strip()]
        return any(model.startswith(p) for p in prefixes)

    def _request_kwargs(self, model: str, messages: list[dict[str, Any]], json_mode: bool,
                        temperature: float, max_tokens: int) -> dict[str, Any]:
        """Build the chat.completions arguments, adapting them for reasoning models."""
        kwargs: dict[str, Any] = dict(model=model, messages=messages, temperature=temperature, max_tokens=max_tokens)
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if self._is_reasoning_model(model):
            kwargs["max_tokens"] = max_tokens + max(0, self.settings.llm_reasoning_token_buffer)
            extra: dict[str, Any] = {"include_reasoning": False}
            if model.startswith("openai/gpt-oss") and self.settings.llm_reasoning_effort:
                extra["reasoning_effort"] = self.settings.llm_reasoning_effort
            kwargs["extra_body"] = extra
        return kwargs

    @staticmethod
    def _delay(attempt: int, exc: Optional[Exception]) -> float:
        """Exponential backoff with full jitter; honours a Retry-After header when present."""
        retry_after = None
        resp = getattr(exc, "response", None)
        if resp is not None:
            try:
                retry_after = float(resp.headers.get("retry-after", ""))
            except (TypeError, ValueError):
                retry_after = None
        base = min(8.0, 0.5 * (2 ** attempt))
        delay = base + random.uniform(0, base)
        if retry_after is not None:
            delay = max(delay, min(retry_after, 20.0))
        return delay

    # ------------------------------------------------------------------ speech
    async def transcribe(self, audio: bytes, filename: str, mock: Callable[[], str]) -> str:
        """Speech-to-text with Groq Whisper (v2)."""
        if self._primary is None:
            self.stats.mock_calls += 1
            return mock()
        from openai import APIConnectionError, APIStatusError, APITimeoutError
        last: Optional[Exception] = None
        for attempt in range(self.settings.llm_max_retries + 1):
            try:
                async with self.sem:
                    resp = await self._primary.audio.transcriptions.create(model=self.settings.model_stt, file=(filename, audio))
                return (getattr(resp, "text", "") or "").strip()
            except (APITimeoutError, APIConnectionError) as exc:
                last = exc
            except APIStatusError as exc:
                last = exc
                if exc.status_code not in RETRYABLE_STATUS:
                    break
            if attempt < self.settings.llm_max_retries:
                await asyncio.sleep(self._delay(attempt, last))
        raise LLMUnavailable(f"transcription failed: {last}")


_client: Optional[LLMClient] = None


def get_llm() -> LLMClient:
    global _client
    if _client is None:
        _client = LLMClient()
    return _client


def set_llm(client: Optional[LLMClient]) -> None:
    global _client
    _client = client


_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)


def _strip_reasoning(text: str) -> str:
    """Remove any <think>…</think> block a reasoning model may still put in the answer."""
    return _THINK_RE.sub("", text).strip()