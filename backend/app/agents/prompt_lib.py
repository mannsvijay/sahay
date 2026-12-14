"""Loads prompt templates from ``agents/prompts/*.txt`` and fills ``{placeholders}`` safely.

Templates contain literal JSON braces, so ``str.format`` is not used: only the
named placeholders passed in are replaced.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

PROMPT_DIR = Path(__file__).resolve().parent / "prompts"


@lru_cache
def load(name: str) -> str:
    return (PROMPT_DIR / f"{name}.txt").read_text(encoding="utf-8")


def render(name: str, **values: Any) -> str:
    text = load(name)
    for key, val in values.items():
        if not isinstance(val, str):
            val = json.dumps(val, ensure_ascii=False)
        text = text.replace("{" + key + "}", val)
    return text


def parse_json(text: str) -> dict[str, Any]:
    """Parse a JSON object from an LLM reply, tolerating code fences or extra text."""
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object in reply")
    return json.loads(text[start:end + 1])


def trim_history(messages: list[dict], keep: int = 6) -> list[dict]:
    """Keep only the last ``keep`` chat messages (token budget, PRD 9.2)."""
    return messages[-keep:]
