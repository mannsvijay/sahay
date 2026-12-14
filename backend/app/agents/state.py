"""LangGraph state (PRD 7.1, plus a few fields documented in DECISIONS.md)."""
from __future__ import annotations

from typing import Any, Literal, Optional, TypedDict


class SahayState(TypedDict, total=False):
    # --- PRD 7.1 fields ---
    session_id: str
    messages: list[dict]            # chat history [{role, content}]
    language: Literal["hi", "en", "hinglish"]
    intent: str                     # latest classified intent
    profile: dict                   # structured user profile
    missing_fields: list[str]       # fields still unknown that matter
    followups_asked: int            # counter, max 3 per round
    results: dict                   # eligible / almost / unknown lists
    retrieved_docs: list[dict]      # RAG results
    draft_reply: str
    final_reply: str
    guardrail_passed: bool
    # --- additional fields ---
    user_message: str               # the current turn's message
    pending_field: Optional[str]    # field Sahay asked about last turn
    asked_fields: list[str]         # fields asked in this round
    next_field: Optional[str]       # chosen by select_followup
    followup_question: Optional[str]
    followup_field: Optional[str]
    chips: list[dict]
    notes: list[str]                # unit-conversion notes etc. shown to the user
    checklist: list[dict]
    shown_scheme_ids: list[str]     # eligible scheme ids last shown (for follow-up questions)
    target_scheme_ids: list[str]    # schemes a question is about
    unknown_scheme_name: Optional[str]
    why: dict[str, str]             # scheme_id -> "why you qualify"
    guardrail_attempts: int
    guardrail_sources: list[str]
    simple_mode: bool
    for_someone_else: bool
    language_hint: Optional[str]
    response: dict[str, Any]        # final API payload
    results_fresh: bool             # True when this turn produced new eligibility results
