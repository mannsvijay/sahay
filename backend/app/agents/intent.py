"""Intent classification: deterministic keyword rules + small-LLM classifier.

The rules handle clear cases (and mock mode); the LLM is asked only when the
rules are unsure. Context matters: if Sahay just asked a follow-up question,
a short reply is treated as profile_info.
"""
from __future__ import annotations

import re
from typing import Any, Optional

from app.agents import prompt_lib
from app.agents.extract_rules import extract
from app.agents.scheme_lookup import mentioned_schemes, unknown_scheme_name
from app.llm.client import LLMClient

INTENTS = ("profile_info", "scheme_question", "checklist_request", "greeting", "out_of_scope")

GREETING = r"^\s*(hi+|hello+|hey+|namaste|namaskar|namaskaar|pranam|ram ram|salaam|salam|good (morning|evening|afternoon)|thanks?|thank you|dhanyavaad|dhanyavad|shukriya|ok|okay|नमस्ते|नमस्कार|प्रणाम|धन्यवाद|शुक्रिया)[\s!.।]*$"
CHECKLIST = r"(checklist|check list|document list|documents? ki list|kagaz(on)? ki list|kaagaz(on)? ki list|list of documents|all documents|sab(hi)? documents|saare documents|sare kagaz|sabhi kagaz|कागज़ों की सूची|कागजों की सूची|दस्तावेज़ों की सूची|सूची|सारे कागज़|सभी कागज़|combined list|ek list)"
QUESTION = r"(\?|\b(kya|kaise|kaisa|kab|kahan|kitna|kitni|kitne|kaun|kaunsa|kaunsi|kyun|kis|how|what|which|when|where|why|who|tell me|batao|bataiye|explain|details?|documents?|kagaz|kaagaz|apply|link|eligib|paatr|patr|milega|milegi|benefit|laabh|labh)\b|क्या|कैसे|कब|कहाँ|कितना|कितनी|कौन|क्यों|बताइए|बताओ|कागज़|दस्तावेज़|आवेदन|लाभ|पात्र)"
SCHEMEWORD = r"(yojana|yojna|scheme|abhiyan|pension|scholarship|chhatravritti|bima|insurance|loan|card|योजना|पेंशन|छात्रवृत्ति|बीमा|ऋण|लोन)"
OUT_OF_SCOPE = r"\b(weather|mausam|cricket|match|ipl|movie|film|song|gaana|gana|joke|chutkula|recipe|khana banana|capital of|president of|prime minister kaun|who won|score|stock|share price|bitcoin|crypto|girlfriend|boyfriend|love|poem|kavita|code|python|java|homework|translate|horoscope|rashifal|news|khabar|election result|traffic|train time|flight)\b|मौसम|क्रिकेट|फिल्म|गाना|चुटकुला|कविता|राशिफल"


def classify_by_rules(text: str, schemes: list[dict[str, Any]], pending_field: Optional[str],
                      has_results: bool) -> tuple[Optional[str], bool]:
    """Return (intent, confident). intent is None when rules cannot decide."""
    t = text.strip()
    tl = t.lower()
    if not t:
        return "greeting", True
    if re.search(GREETING, tl, flags=re.IGNORECASE):
        return "greeting", True
    mentioned = mentioned_schemes(t, schemes)
    fields, _ = extract(t, expected_field=pending_field)
    is_question = bool(re.search(QUESTION, tl, flags=re.IGNORECASE))
    if re.search(CHECKLIST, tl, flags=re.IGNORECASE) and not mentioned:
        return "checklist_request", True
    if pending_field and fields and not (is_question and (mentioned or unknown_scheme_name(t, schemes))):
        return "profile_info", True
    if mentioned and is_question:
        return "scheme_question", True
    if unknown_scheme_name(t, schemes) and is_question:
        return "scheme_question", True
    if re.search(OUT_OF_SCOPE, tl, flags=re.IGNORECASE) and not (set(fields) - {"state", "residence"}) and not mentioned:
        return "out_of_scope", True
    if fields and len(fields) >= 2:
        return "profile_info", True
    if fields and not is_question:
        return "profile_info", True
    if is_question and (re.search(SCHEMEWORD, tl, flags=re.IGNORECASE) or has_results):
        return "scheme_question", True
    if pending_field:
        return "profile_info", False
    if fields:
        return "profile_info", False
    return None, False


async def classify(llm: LLMClient, text: str, schemes: list[dict[str, Any]], pending_field: Optional[str],
                   pending_question: Optional[str], has_results: bool) -> str:
    intent, confident = classify_by_rules(text, schemes, pending_field, has_results)
    if confident and intent:
        return intent
    fallback = intent or "out_of_scope"

    def mock() -> str:
        return '{"intent": "%s"}' % fallback

    raw = await llm.complete(
        "intent",
        [{"role": "system", "content": prompt_lib.render("intent", pending_question=pending_question or "")},
         {"role": "user", "content": text}],
        mock=mock, json_mode=True, max_tokens=30,
    )
    try:
        label = prompt_lib.parse_json(raw).get("intent")
    except (ValueError, TypeError):
        label = None
    return label if label in INTENTS else fallback
