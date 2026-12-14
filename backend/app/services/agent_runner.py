"""Runs one chat turn through the LangGraph agent and manages session state."""
from __future__ import annotations

import logging
import time
from collections import Counter
from typing import Any, Optional

from app.agents.graph import build_graph
from app.config import get_settings
from app.llm.client import LLMClient, get_llm
from app.models.schemas import PROFILE_FIELDS, merge_profile
from app.rag.retriever import Retriever, get_retriever
from app.services.data_store import DataStore, get_store
from app.services.sessions import SessionStore

log = logging.getLogger(__name__)

TRANSIENT_DEFAULTS: dict[str, Any] = {
    "intent": "", "draft_reply": "", "final_reply": "", "guardrail_passed": True, "notes": [], "chips": [],
    "followup_question": None, "followup_field": None, "checklist": [], "why": {}, "results": {}, "results_fresh": False,
    "retrieved_docs": [], "target_scheme_ids": [], "unknown_scheme_name": None, "guardrail_attempts": 0,
    "guardrail_sources": [], "next_field": None, "missing_fields": [],
}


class Analytics:
    """Anonymous, in-memory counters only (PRD 10: nothing else is stored)."""

    def __init__(self) -> None:
        self.turns = 0
        self.intents: Counter[str] = Counter()
        self.matched: Counter[str] = Counter()
        self.total_latency = 0.0

    def record(self, intent: str, scheme_ids: list[str], seconds: float) -> None:
        self.turns += 1
        self.intents[intent] += 1
        self.matched.update(scheme_ids)
        self.total_latency += seconds

    def summary(self) -> dict[str, Any]:
        return {"turns": self.turns, "intents": dict(self.intents), "top_schemes": self.matched.most_common(10),
                "avg_latency_s": round(self.total_latency / self.turns, 3) if self.turns else 0.0}


class AgentRunner:
    def __init__(self, store: Optional[DataStore] = None, llm: Optional[LLMClient] = None,
                 retriever: Optional[Retriever] = None, sessions: Optional[SessionStore] = None) -> None:
        self.store = store or get_store()
        self.llm = llm or get_llm()
        self.retriever = retriever or get_retriever()
        self.sessions = sessions or SessionStore(get_settings().session_ttl_minutes)
        self.graph = build_graph(self.store, self.llm, self.retriever)
        self.results_graph = build_graph(self.store, self.llm, self.retriever, entry="eligibility")
        self.analytics = Analytics()

    def rebuild(self) -> None:
        """Re-index after an admin edit."""
        self.retriever.build(self.store.all(), self.store.documents)
        self.graph = build_graph(self.store, self.llm, self.retriever)
        self.results_graph = build_graph(self.store, self.llm, self.retriever, entry="eligibility")

    def new_session(self) -> str:
        return self.sessions.create()

    async def chat(self, session_id: Optional[str], message: str, simple_mode: bool = False, for_someone_else: bool = False,
                   language_hint: Optional[str] = None, profile_patch: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        started = time.perf_counter()
        state = self.sessions.get(session_id)
        if state is None:
            session_id = self.sessions.create()
            state = self.sessions.get(session_id) or {}
        if for_someone_else != bool(state.get("for_someone_else")) and state.get("profile"):
            # switching between "me" and "someone else" starts a fresh profile
            state.update({"profile": {}, "asked_fields": [], "followups_asked": 0, "pending_field": None, "shown_scheme_ids": []})
        if profile_patch:
            patch = {k: v for k, v in profile_patch.items() if k in PROFILE_FIELDS}
            state["profile"] = merge_profile(state.get("profile") or {}, patch)
        state.update(TRANSIENT_DEFAULTS)
        state.update({"user_message": message.strip(), "simple_mode": simple_mode, "for_someone_else": for_someone_else,
                      "language_hint": language_hint})
        if profile_patch and not message.strip():
            # an edit from the "Did I understand correctly?" panel: recompute results without new text
            state.update({"user_message": "", "intent": "profile_info", "pending_field": None})
            out = await self.results_graph.ainvoke(state)
        else:
            out = await self.graph.ainvoke(state)
        self.sessions.save(session_id, out)
        resp = dict(out["response"])
        resp["session_id"] = session_id
        self.analytics.record(resp["intent"], [c["id"] for c in resp.get("results", {}).get("eligible", [])], time.perf_counter() - started)
        return resp


_runner: Optional[AgentRunner] = None


def get_runner() -> AgentRunner:
    global _runner
    if _runner is None:
        _runner = AgentRunner()
    return _runner


def set_runner(runner: Optional[AgentRunner]) -> None:
    global _runner
    _runner = runner
