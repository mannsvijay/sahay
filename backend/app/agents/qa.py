"""Grounded Q&A (PRD 7.2 'retrieve' + 'answer_question').

Answers come only from retrieved scheme chunks. If the user names a scheme
that is not in the verified database, Sahay says it has no information rather
than guessing (FR8).
"""
from __future__ import annotations

import re
from typing import Any, Optional

from app.agents import prompt_lib
from app.agents.scheme_lookup import mentioned_schemes, unknown_scheme_name
from app.llm.client import LLMClient
from app.rag.retriever import Retriever
from app.services import text as T

MIN_SCORE = 0.12  # below this cosine similarity, retrieval is considered a miss


def section_for(question: str) -> str:
    q = question.lower()
    if re.search(r"(document|kagaz|kaagaz|kagzat|papers|praman|certificate|कागज़|कागज|दस्तावेज़|दस्तावेज|प्रमाण)", q):
        return "documents"
    if re.search(r"(apply|kaise|how to|process|register|registration|aavedan|avedan|form|kahan|where|link|website|आवेदन|कैसे|कहाँ|पंजीकरण)", q):
        return "steps"
    if re.search(r"(eligib|who can|kaun|paatr|patr|shart|condition|age limit|income limit|पात्र|कौन|शर्त)", q):
        return "eligibility"
    if re.search(r"(benefit|kitna|kitni|kitne|amount|paisa|paise|milega|milegi|labh|laabh|rupay|how much|लाभ|कितना|कितनी|मिलेगा|मिलेगी|राशि)", q):
        return "benefit"
    return "overview"


def resolve_targets(question: str, schemes: list[dict[str, Any]], shown_ids: list[str]) -> tuple[list[str], Optional[str]]:
    """Return (scheme ids the question is about, unknown scheme name if any)."""
    ids = mentioned_schemes(question, schemes)
    if ids:
        return ids[:3], None
    unknown = unknown_scheme_name(question, schemes)
    if unknown:
        return [], unknown
    if len(shown_ids) == 1:
        return shown_ids, None
    return [], None


def retrieve(retriever: Retriever, question: str, targets: list[str], shown_ids: list[str], lang: str) -> list[dict[str, Any]]:
    rlang = "hi" if lang == "hi" else "en"
    if targets:
        return retriever.query(question, k=6, scheme_ids=targets, lang=rlang)
    hits = retriever.query(question, k=6, scheme_ids=shown_ids or None, lang=rlang)
    if not hits or hits[0]["score"] < MIN_SCORE:
        hits = retriever.query(question, k=6, lang=rlang)
    return [h for h in hits if h["score"] >= MIN_SCORE]


def template_answer(question: str, scheme: dict[str, Any], documents: dict[str, dict[str, str]], lang: str) -> str:
    """Deterministic answer assembled only from the scheme's database fields."""
    key = "hi" if lang == "hi" else "en"
    sec = section_for(question)
    name = scheme["name"][key]
    lines = [f"**{name}**"]
    if sec == "documents":
        lines.append(T.t("qa_label_docs", lang) + ":")
        lines += [f"• {documents.get(d, {}).get(key, d)}" for d in scheme["documents"]]
    elif sec == "steps":
        lines.append(T.t("qa_label_steps", lang) + ":")
        lines += [f"{i + 1}. {s}" for i, s in enumerate(scheme["steps"][key])]
    elif sec == "eligibility":
        lines.append(T.t("qa_label_who", lang) + ": " + T.requirement(scheme["eligibility"], lang))
        if scheme.get("description"):
            lines.append(scheme["description"][key])
    elif sec == "benefit":
        lines.append(T.t("qa_label_benefit", lang) + ": " + scheme["benefit"][key])
    else:
        if scheme.get("description"):
            lines.append(scheme["description"][key])
        lines.append(T.t("qa_label_benefit", lang) + ": " + scheme["benefit"][key])
    lines.append(T.t("qa_label_link", lang) + ": " + scheme["apply_url"])
    return "\n".join(lines)


async def answer(llm: LLMClient, question: str, chunks: list[dict[str, Any]], schemes_by_id: dict[str, dict[str, Any]],
                 documents: dict[str, dict[str, str]], lang: str, force_template: bool = False,
                 regenerate: bool = False) -> tuple[str, list[str]]:
    """Return (answer text, ids of schemes used)."""
    if not chunks:
        return T.t("qa_not_found", lang) + " https://www.myscheme.gov.in", []
    used: list[str] = []
    for c in chunks:
        sid = c["metadata"]["scheme_id"]
        if sid not in used:
            used.append(sid)
    primary = schemes_by_id[used[0]]

    def mock() -> str:
        return template_answer(question, primary, documents, lang)

    if force_template:
        return mock(), used[:1]
    context = "\n\n".join(c["text"] for c in chunks)[:5000]
    not_found = T.t("qa_not_found", lang)
    raw = await llm.complete(
        "answer",
        [{"role": "system", "content": prompt_lib.render("answer", context=context, question=question, language=lang, not_found=not_found)},
         {"role": "user", "content": question}],
        mock=mock, max_tokens=500, temperature=0.5 if regenerate else 0.1, use_cache=not regenerate,
    )
    text = raw.strip() or mock()
    return text, used
