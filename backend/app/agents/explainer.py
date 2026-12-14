"""Explainer agent: 'why you qualify' lines + result summary (PRD 7.2 'explain').

The template line built from the matched rules is always available and is
used as the fallback. In LLM mode one small-model call rewrites all lines in
simple language; any rewritten line that introduces a number not present in
its input is rejected and the template line is kept.
"""
from __future__ import annotations

import json
import re
from typing import Any

from app.agents import prompt_lib
from app.engine.matcher import SchemeResult
from app.llm.client import LLMClient
from app.services import text as T

NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers_in(s: str) -> set[str]:
    return {n.replace(",", "").rstrip(".") for n in NUM_RE.findall(s)}


def template_whys(eligible: list[SchemeResult], profile: dict[str, Any], lang: str, simple: bool) -> dict[str, str]:
    return {r.scheme_id: T.why_line(r.passed, profile, lang, limit=1 if simple else 3) for r in eligible}


async def explain(llm: LLMClient, eligible: list[SchemeResult], schemes: dict[str, dict[str, Any]],
                  profile: dict[str, Any], lang: str, simple: bool, for_other: bool, force_template: bool = False,
                  regenerate: bool = False) -> dict[str, str]:
    base = template_whys(eligible, profile, lang, simple)
    if force_template or not eligible:
        return base
    items = [{"scheme_id": r.scheme_id, "scheme": T.scheme_text(schemes[r.scheme_id], "name", lang), "reason": base[r.scheme_id]}
             for r in eligible[:12]]
    audience = "Talk about the person in the third person (the user is checking for someone else)." if for_other else "Speak directly to the person (you)."
    if simple:
        audience += " Use extra-simple words and one short sentence."

    def mock() -> str:
        return json.dumps({"why": {i["scheme_id"]: i["reason"] for i in items}}, ensure_ascii=False)

    raw = await llm.complete(
        "explain",
        [{"role": "user", "content": prompt_lib.render("explain", language=lang, audience_note=audience, items=items)}],
        mock=mock, json_mode=True, max_tokens=900, temperature=0.6 if regenerate else 0.3, use_cache=not regenerate,
    )
    try:
        data = prompt_lib.parse_json(raw).get("why", {})
    except (ValueError, TypeError):
        return base
    out = dict(base)
    for i in items:
        sid = i["scheme_id"]
        new = data.get(sid)
        if isinstance(new, str) and new.strip() and numbers_in(new) <= numbers_in(i["reason"]):
            out[sid] = new.strip()
    return out


def summary(eligible_ids: list[str], almost_n: int, unknown_n: int, schemes: dict[str, dict[str, Any]],
            lang: str, simple: bool) -> str:
    """Short reply text shown above the cards (built only from templates and scheme names)."""
    n = len(eligible_ids)
    parts: list[str] = []
    if n == 0:
        parts.append(T.t("results_none", lang))
    else:
        parts.append(T.t("results_intro_one", lang) if n == 1 else T.t("results_intro", lang, n=n))
        if not simple and n > 1:
            top = [T.scheme_text(schemes[s], "name", lang) for s in eligible_ids[:3]]
            parts.append(T.t("results_top", lang, v=", ".join(top)))
    if almost_n and not simple:
        parts.append(T.t("almost_line", lang, n=almost_n))
    if unknown_n and not simple:
        parts.append(T.t("unknown_line", lang, n=unknown_n))
    if n:
        parts.append(T.t("cards_hint", lang))
    return " ".join(parts)
