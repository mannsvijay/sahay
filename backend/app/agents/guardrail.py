"""Guardrail agent (PRD 9.3): verifies a reply against source data before it is shown.

1. Code check — every ₹ amount and every scheme-like name in the reply must exist in the sources.
2. LLM check (small model) — "Does this reply contain claims not supported by these sources? YES/NO".
If the check fails the reply is regenerated once; if it fails again a safe,
template-only reply built from database fields is used.
"""
from __future__ import annotations

import re
from typing import Any

from app.agents import prompt_lib
from app.agents.scheme_lookup import mentioned_schemes
from app.llm.client import LLMClient

AMOUNT_RE = re.compile(
    r"(?:₹|rs\.?|inr|rupees?|rupaye|रुपये|रुपए|रु\.?)\s*([\d,]+(?:\.\d+)?)\s*(lakh|lac|लाख|crore|करोड़|hazar|हज़ार|हजार|thousand|k)?"
    r"|([\d,]+(?:\.\d+)?)\s*(lakh|lac|लाख|crore|करोड़)\b",
    re.IGNORECASE,
)
NAME_RE = re.compile(r"((?:[A-Z][\w\-]*\s+){1,5})(Yojana|Yojna|Scheme|Abhiyan|Mission)\b|((?:[ऀ-ॿ]+\s+){1,5})(योजना|अभियान|मिशन)")
DEV_DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def _to_int(num: str, unit: str | None) -> int:
    v = float(num.replace(",", ""))
    u = (unit or "").lower()
    if u in ("lakh", "lac", "लाख"):
        v *= 100_000
    elif u in ("crore", "करोड़"):
        v *= 10_000_000
    elif u in ("hazar", "हज़ार", "हजार", "thousand", "k"):
        v *= 1_000
    return int(round(v))


def amounts(text: str) -> set[int]:
    text = text.translate(DEV_DIGITS)
    out: set[int] = set()
    for m in AMOUNT_RE.finditer(text):
        if m.group(1):
            if not re.search(r"\d", m.group(1)):
                continue
            out.add(_to_int(m.group(1), m.group(2)))
        elif m.group(3):
            out.add(_to_int(m.group(3), m.group(4)))
    return out


def allowed_numbers(source_text: str) -> set[int]:
    """Every amount in the sources, plus bare numbers (and their lakh/thousand readings)."""
    src = source_text.translate(DEV_DIGITS)
    allowed = amounts(src)
    for n in re.findall(r"\d[\d,]*(?:\.\d+)?", src):
        try:
            v = float(n.replace(",", ""))
        except ValueError:
            continue
        allowed.add(int(round(v)))
    return allowed


def code_check(reply: str, source_text: str, schemes: list[dict[str, Any]]) -> tuple[bool, list[str]]:
    """Return (passed, problems)."""
    problems: list[str] = []
    allowed = allowed_numbers(source_text)
    for a in amounts(reply):
        if a not in allowed:
            problems.append(f"amount ₹{a} not in sources")
    # Sahay's own fixed reply templates are trusted text (e.g. the refusal message quoting the user)
    from app.services.text import phrases
    templates = " ".join(v for entry in phrases()["replies"].values() for v in entry.values())
    src_low = (source_text + "\n" + templates).lower()
    for m in NAME_RE.finditer(reply):
        phrase = (m.group(0) or "").strip()
        if not phrase:
            continue
        if phrase.lower() in src_low or mentioned_schemes(phrase, schemes):
            continue
        # allow generic phrases like "this scheme" / "इस योजना"
        head = (m.group(1) or m.group(3) or "").strip().lower()
        if head in {"this", "the", "that", "any", "a", "each", "every", "इस", "उस", "यह", "वह", "किसी", "हर"} or len(head) <= 2:
            continue
        problems.append(f"unknown scheme name '{phrase}'")
    return (not problems), problems


async def llm_check(llm: LLMClient, reply: str, source_text: str) -> bool:
    """Return True if the small model says the reply is supported (answers NO to the hallucination question)."""
    raw = await llm.complete(
        "guardrail",
        [{"role": "user", "content": prompt_lib.render("guardrail", sources=source_text[:6000], reply=reply)}],
        mock=lambda: "NO", max_tokens=3, temperature=0.0,
    )
    return not raw.strip().upper().startswith("YES")


def sources_for(scheme_ids: list[str], schemes: dict[str, dict[str, Any]], documents: dict[str, dict[str, str]],
                extra: list[str]) -> str:
    """Flatten the source records the reply may draw on into one text block."""
    parts: list[str] = list(extra)
    for sid in scheme_ids:
        s = schemes.get(sid)
        if not s:
            continue
        parts.append(f"{s['name']['en']} | {s['name']['hi']} | {', '.join(s.get('aliases', []))}")
        parts.append(s["benefit"]["en"] + " | " + s["benefit"]["hi"])
        if s.get("description"):
            parts.append(s["description"]["en"] + " | " + s["description"]["hi"])
        parts.extend(s["steps"]["en"] + s["steps"]["hi"])
        parts.append(" ".join(documents.get(d, {}).get("en", d) + " " + documents.get(d, {}).get("hi", "") for d in s["documents"]))
        parts.append(_rules_text(s["eligibility"]))
        parts.append(s["apply_url"] + " " + s["source_url"] + " " + s["last_verified"])
    return "\n".join(parts)


def _rules_text(node: dict[str, Any]) -> str:
    if "field" in node:
        v = node.get("value")
        return f"{node['field']} {node['op']} {v if not isinstance(v, list) else ' '.join(map(str, v))}"
    key = "all" if node.get("all") is not None else "any"
    return " ; ".join(_rules_text(c) for c in node[key])
