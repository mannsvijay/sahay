"""LangGraph definition (PRD 7.3).

START -> detect_language -> classify_intent
  profile_info      -> intake -> select_followup
                         critical field missing & asked < 3 -> ask_followup -> respond
                         enough info -> eligibility -> explain -> guardrail -> respond
  scheme_question   -> retrieve -> answer_question -> guardrail -> respond
  checklist_request -> build_checklist -> respond
  greeting          -> respond
  out_of_scope      -> respond
Guardrail failure: regenerate once, then fall back to a template reply built only from database fields.
"""
from __future__ import annotations

import json
import logging
from typing import Any

from langgraph.graph import END, START, StateGraph

from app.agents import explainer, guardrail, intake, intent, qa
from app.agents import prompt_lib
from app.agents.language import detect_language
from app.agents.state import SahayState
from app.engine.checklist import build_checklist
from app.engine.followup import select_followup
from app.engine.matcher import match_all
from app.llm.client import LLMClient
from app.models.schemas import CRITICAL_FIELDS, merge_profile
from app.rag.retriever import Retriever
from app.services import text as T
from app.services.data_store import DataStore

log = logging.getLogger(__name__)
MAX_FOLLOWUPS_PER_ROUND = 3


def build_graph(store: DataStore, llm: LLMClient, retriever: Retriever, entry: str = "detect_language"):
    """Compile the Sahay agent graph with its dependencies bound.

    entry="eligibility" builds the same graph starting at the eligibility node
    (used to recompute results after the user edits their profile in the UI).
    """

    # ------------------------------------------------------------------ helpers
    def lang_of(state: SahayState) -> str:
        return state.get("language") or "en"

    def personalise(text: str, state: SahayState) -> str:
        return T.to_other(text, lang_of(state)) if state.get("for_someone_else") else text

    def card(sid: str, why: str, lang: str) -> dict[str, Any]:
        s = store.get(sid)
        return {
            "id": sid,
            "name": T.scheme_text(s, "name", lang),
            "benefit": T.scheme_text(s, "benefit", lang),
            "why": why,
            "documents": [store.doc_name(d, lang) for d in s["documents"]],
            "steps": T.scheme_text(s, "steps", lang),
            "apply_url": s["apply_url"],
            "source_url": s["source_url"],
            "last_verified": s["last_verified"],
            "level": s["level"],
            "state": s["state"],
            "category": s["category"],
        }

    # ------------------------------------------------------------------ nodes
    async def detect_language_node(state: SahayState) -> dict:
        msg = state.get("user_message", "")
        lang, confident = detect_language(msg, state.get("language"))
        if not confident or lang is None:
            hint = state.get("language_hint")
            if hint:
                lang = hint
            elif llm.is_mock:
                lang = lang or "en"
            else:
                raw = await llm.complete("language", [{"role": "system", "content": prompt_lib.load("language")}, {"role": "user", "content": msg}],
                                         mock=lambda: '{"language": "en"}', json_mode=True, max_tokens=15)
                try:
                    lang = prompt_lib.parse_json(raw).get("language")
                except (ValueError, TypeError):
                    lang = None
                if lang not in ("hi", "en", "hinglish"):
                    lang = state.get("language") or "en"
        return {"language": lang}

    async def classify_intent_node(state: SahayState) -> dict:
        pending = state.get("pending_field")
        pending_q = T.question(pending, lang_of(state)) if pending else None
        label = await intent.classify(llm, state.get("user_message", ""), store.all(), pending, pending_q,
                                      bool(state.get("shown_scheme_ids")))
        return {"intent": label}

    async def intake_node(state: SahayState) -> dict:
        profile = dict(state.get("profile") or {})
        fields, notes = await intake.run_intake(llm, state.get("user_message", ""), profile, state.get("pending_field"), store.units)
        new_profile = merge_profile(profile, fields)
        lang = lang_of(state)
        note_texts = []
        for n in notes:
            if n.get("type") == "land":
                note_texts.append(T.t("land_note", lang, raw=n["raw"], acres=n["acres"], state=T.state_name(n["state"], lang)))
        asked = list(state.get("asked_fields") or [])
        return {"profile": new_profile, "notes": note_texts, "pending_field": None, "asked_fields": asked}

    async def select_followup_node(state: SahayState) -> dict:
        profile = state["profile"]
        results = match_all(store.applicable(profile.get("state")), profile)
        nxt = select_followup(results, profile, asked=state.get("asked_fields") or [])
        missing = sorted({f for r in results.unknown if r.could_be_eligible for f in r.missing_fields})
        return {"next_field": nxt, "missing_fields": missing}

    def route_after_select(state: SahayState) -> str:
        nxt = state.get("next_field")
        if nxt in CRITICAL_FIELDS and state["profile"].get(nxt) is None and (state.get("followups_asked") or 0) < MAX_FOLLOWUPS_PER_ROUND:
            return "ask_followup"
        return "eligibility"

    async def phrase_question(field: str, state: SahayState) -> str:
        lang = lang_of(state)
        base = T.question(field, lang)
        if llm.is_mock or state.get("simple_mode"):
            return personalise(base, state)
        audience = "The user is asking on behalf of someone else, so ask about 'them'." if state.get("for_someone_else") else ""
        raw = await llm.complete("followup", [{"role": "user", "content": prompt_lib.render("followup", language=lang, question=base, audience_note=audience)}],
                                 mock=lambda: personalise(base, state), max_tokens=80, temperature=0.3)
        text = raw.strip().strip('"')
        # reject rephrasings that add numbers or are too long
        if not text or len(text) > 220 or explainer.numbers_in(text) - explainer.numbers_in(base):
            return personalise(base, state)
        return text

    async def ask_followup_node(state: SahayState) -> dict:
        field = state["next_field"]
        q = await phrase_question(field, state)
        lang = lang_of(state)
        asked = list(state.get("asked_fields") or []) + [field]
        reply = q
        if state.get("profile") and any(v is not None for v in state["profile"].values()):
            reply = T.t("followup_ack", lang) + " " + q
        return {
            "pending_field": field, "asked_fields": asked, "followups_asked": (state.get("followups_asked") or 0) + 1,
            "followup_question": q, "followup_field": field, "chips": T.chips(field, lang),
            "draft_reply": reply, "final_reply": reply,
        }

    async def eligibility_node(state: SahayState) -> dict:
        profile = state["profile"]
        lang = lang_of(state)
        res = match_all(store.applicable(profile.get("state")), profile)
        almost = []
        for r in res.almost:
            s = store.get(r.scheme_id)
            almost.append({"id": r.scheme_id, "name": T.scheme_text(s, "name", lang), "benefit": T.scheme_text(s, "benefit", lang),
                           "missing_condition": personalise(T.requirement(r.failed[0], lang), state), "apply_url": s["apply_url"],
                           "last_verified": s["last_verified"]})
        unknown = []
        for r in res.unknown:
            if not r.could_be_eligible:
                continue
            s = store.get(r.scheme_id)
            unknown.append({"id": r.scheme_id, "name": T.scheme_text(s, "name", lang),
                            "needs": [T.field_label(f, lang) for f in sorted(r.missing_fields)]})
        # optional follow-up to unlock more schemes (starts a new round)
        asked_before = list(state.get("asked_fields") or [])
        nxt = select_followup(res, profile, asked=asked_before)
        fq, ff, chips = None, None, []
        if nxt and profile.get(nxt) is None:
            fq = await phrase_question(nxt, state)
            ff, chips = nxt, T.chips(nxt, lang)
        return {
            "results": {"_eligible_results": res.eligible, "almost": almost, "unknown": unknown},
            "shown_scheme_ids": [r.scheme_id for r in res.eligible],
            "followups_asked": 1 if ff else 0, "asked_fields": asked_before + ([ff] if ff else []),
            "pending_field": ff, "followup_field": ff, "followup_question": fq, "chips": chips,
            "guardrail_attempts": 0, "results_fresh": True,
        }

    async def explain_node(state: SahayState) -> dict:
        lang = lang_of(state)
        eligible = state["results"]["_eligible_results"]
        force = (state.get("guardrail_attempts") or 0) >= 2
        whys = await explainer.explain(llm, eligible, store.schemes, state["profile"], lang, bool(state.get("simple_mode")),
                                       bool(state.get("for_someone_else")), force_template=force,
                                       regenerate=(state.get("guardrail_attempts") or 0) == 1)
        whys = {k: personalise(v, state) for k, v in whys.items()}
        ids = [r.scheme_id for r in eligible]
        summ = explainer.summary(ids, len(state["results"]["almost"]), len(state["results"]["unknown"]), store.schemes, lang,
                                 bool(state.get("simple_mode")))
        summ = personalise(summ, state)
        if state.get("followup_question"):
            summ += "\n\n" + T.t("followup_more", lang, q=state["followup_question"])
        return {"why": whys, "draft_reply": summ}

    async def retrieve_node(state: SahayState) -> dict:
        q = state.get("user_message", "")
        targets, unknown = qa.resolve_targets(q, store.all(), state.get("shown_scheme_ids") or [])
        if unknown:
            return {"retrieved_docs": [], "target_scheme_ids": [], "unknown_scheme_name": unknown}
        docs = qa.retrieve(retriever, q, targets, state.get("shown_scheme_ids") or [], lang_of(state))
        return {"retrieved_docs": docs, "target_scheme_ids": targets, "unknown_scheme_name": None, "guardrail_attempts": 0}

    async def answer_node(state: SahayState) -> dict:
        lang = lang_of(state)
        if state.get("unknown_scheme_name"):
            return {"draft_reply": T.t("qa_unknown_scheme", lang, v=state["unknown_scheme_name"]), "guardrail_sources": []}
        q = state.get("user_message", "")
        docs = state.get("retrieved_docs") or []
        if not docs and not state.get("target_scheme_ids") and not state.get("shown_scheme_ids"):
            return {"draft_reply": T.t("qa_which_scheme", lang), "guardrail_sources": []}
        force = (state.get("guardrail_attempts") or 0) >= 2
        text, used = await qa.answer(llm, q, docs, store.schemes, store.documents, lang, force_template=force,
                                     regenerate=(state.get("guardrail_attempts") or 0) == 1)
        return {"draft_reply": text, "guardrail_sources": used}

    async def guardrail_node(state: SahayState) -> dict:
        attempts = (state.get("guardrail_attempts") or 0) + 1
        lang = lang_of(state)
        draft = state.get("draft_reply", "")
        if state.get("intent") == "scheme_question" and (state.get("unknown_scheme_name") or not state.get("guardrail_sources")):
            # fixed refusal / "which scheme?" templates: nothing from the LLM to verify
            return {"guardrail_passed": True, "guardrail_attempts": attempts}
        profile_vals = [str(v) for v in (state.get("profile") or {}).values() if v is not None]
        extra = [state.get("user_message", ""), " ".join(profile_vals), T.t("qa_not_found", lang)]
        if state.get("intent") == "scheme_question":
            ids = state.get("guardrail_sources") or []
            text_to_check = draft
        else:
            ids = state.get("shown_scheme_ids") or []
            text_to_check = draft + "\n" + "\n".join((state.get("why") or {}).values())
            extra.append(" ".join(T.fmt_inr(float(v)) for v in profile_vals if v.replace(".", "", 1).isdigit()))
        src = guardrail.sources_for(ids, store.schemes, store.documents, extra)
        ok, problems = guardrail.code_check(text_to_check, src, store.all())
        if ok and state.get("intent") == "scheme_question" and ids and not llm.is_mock:
            ok = await guardrail.llm_check(llm, draft, src)
            if not ok:
                problems.append("LLM check flagged unsupported claims")
        if problems:
            log.info("Guardrail attempt %d failed: %s", attempts, problems)
        return {"guardrail_passed": ok, "guardrail_attempts": attempts}

    def route_after_guardrail(state: SahayState) -> str:
        if state.get("guardrail_passed"):
            return "respond"
        if (state.get("guardrail_attempts") or 0) < 3:
            # attempt 1 failed -> regenerate; attempt 2 failed -> template fallback (forced in the generator)
            return "answer_question" if state.get("intent") == "scheme_question" else "explain"
        return "respond"

    async def build_checklist_node(state: SahayState) -> dict:
        lang = lang_of(state)
        ids = state.get("shown_scheme_ids") or []
        if not ids:
            return {"checklist": [], "draft_reply": personalise(T.t("checklist_empty", lang), state)}
        cl = build_checklist(ids, store.schemes, store.documents, lang)
        return {"checklist": cl, "draft_reply": T.t("checklist_intro", lang, n=len(ids))}

    async def respond_node(state: SahayState) -> dict:
        lang = lang_of(state)
        it = state.get("intent", "out_of_scope")
        payload: dict[str, Any] = {
            "reply": "", "language": lang, "intent": it, "followup_question": None, "followup_field": None, "chips": [],
            "profile": state.get("profile") or {}, "profile_display": T.profile_display(state.get("profile") or {}, lang),
            "results": {}, "checklist": [], "notes": state.get("notes") or [], "disclaimer": T.disclaimer(lang),
            "guardrail_passed": state.get("guardrail_passed", True),
        }
        if it == "greeting":
            payload["reply"] = personalise(T.t("greeting", lang), state)
        elif it == "out_of_scope":
            payload["reply"] = personalise(T.t("out_of_scope", lang), state)
        elif it == "checklist_request":
            payload["reply"] = state.get("draft_reply", "")
            payload["checklist"] = state.get("checklist") or []
        elif it == "scheme_question":
            payload["reply"] = state.get("draft_reply", "")
            if not state.get("guardrail_passed", True):
                payload["reply"] = T.t("qa_not_found", lang)
        elif it == "profile_info" and state.get("results_fresh"):
            eligible = state["results"]["_eligible_results"]
            whys = state.get("why") or {}
            if not state.get("guardrail_passed", True):
                whys = {k: personalise(v, state) for k, v in explainer.template_whys(eligible, state["profile"], lang, bool(state.get("simple_mode"))).items()}
                payload["reply"] = T.t("safe_fallback", lang)
            else:
                payload["reply"] = state.get("draft_reply", "")
            payload["results"] = {
                "eligible": [card(r.scheme_id, whys.get(r.scheme_id, ""), lang) for r in eligible],
                "almost": state["results"]["almost"],
                "unknown": state["results"]["unknown"],
                "counts": {"eligible": len(eligible), "almost": len(state["results"]["almost"]), "unknown": len(state["results"]["unknown"])},
            }
            payload["checklist"] = build_checklist([r.scheme_id for r in eligible], store.schemes, store.documents, lang)
            payload["followup_question"] = state.get("followup_question")
            payload["followup_field"] = state.get("followup_field")
            payload["chips"] = state.get("chips") or []
        else:  # follow-up question turn
            payload["reply"] = state.get("draft_reply", "")
            payload["followup_question"] = state.get("followup_question")
            payload["followup_field"] = state.get("followup_field")
            payload["chips"] = state.get("chips") or []
        messages = list(state.get("messages") or [])
        messages.append({"role": "user", "content": state.get("user_message", "")})
        messages.append({"role": "assistant", "content": payload["reply"]})
        return {"response": payload, "final_reply": payload["reply"], "messages": messages[-20:]}

    # ------------------------------------------------------------------ wiring
    g = StateGraph(SahayState)
    g.add_node("detect_language", detect_language_node)
    g.add_node("classify_intent", classify_intent_node)
    g.add_node("intake", intake_node)
    g.add_node("select_followup", select_followup_node)
    g.add_node("ask_followup", ask_followup_node)
    g.add_node("eligibility", eligibility_node)
    g.add_node("explain", explain_node)
    g.add_node("retrieve", retrieve_node)
    g.add_node("answer_question", answer_node)
    g.add_node("guardrail", guardrail_node)
    g.add_node("build_checklist", build_checklist_node)
    g.add_node("respond", respond_node)

    g.add_edge(START, entry)
    g.add_edge("detect_language", "classify_intent")
    g.add_conditional_edges("classify_intent", lambda s: s.get("intent", "out_of_scope"), {
        "profile_info": "intake", "scheme_question": "retrieve", "checklist_request": "build_checklist",
        "greeting": "respond", "out_of_scope": "respond",
    })
    g.add_edge("intake", "select_followup")
    g.add_conditional_edges("select_followup", route_after_select, {"ask_followup": "ask_followup", "eligibility": "eligibility"})
    g.add_edge("ask_followup", "respond")
    g.add_edge("eligibility", "explain")
    g.add_edge("explain", "guardrail")
    g.add_edge("retrieve", "answer_question")
    g.add_edge("answer_question", "guardrail")
    g.add_conditional_edges("guardrail", route_after_guardrail, {"respond": "respond", "explain": "explain", "answer_question": "answer_question"})
    g.add_edge("build_checklist", "respond")
    g.add_edge("respond", END)
    return g.compile()


def serialisable(obj: Any) -> Any:
    """Drop non-JSON-serialisable internals (e.g. SchemeResult objects) for session storage/logging."""
    return json.loads(json.dumps(obj, default=lambda o: None))
