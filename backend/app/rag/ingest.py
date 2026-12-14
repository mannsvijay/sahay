"""Turn scheme JSON into retrievable text chunks and index them in ChromaDB (PRD 7.2 'retrieve').

Each scheme produces short, self-contained chunks per section and language:
overview, eligibility, documents, steps. Every chunk carries the scheme id so
answers can always link back to the official source.
"""
from __future__ import annotations

import logging
from typing import Any

from app.services import text as T

log = logging.getLogger(__name__)


def scheme_chunks(scheme: dict[str, Any], documents: dict[str, dict[str, str]]) -> list[dict[str, Any]]:
    chunks: list[dict[str, Any]] = []
    for lang in ("en", "hi"):
        name = scheme["name"][lang]
        other = scheme["name"]["hi" if lang == "en" else "en"]
        aliases = ", ".join(scheme.get("aliases", []))
        desc = (scheme.get("description") or {}).get(lang, "")
        benefit = scheme["benefit"][lang]
        level = scheme["state"] if scheme["level"] == "state" else ("Central" if lang == "en" else "केंद्र")
        rules = T.requirement(scheme["eligibility"], lang)
        docs = "; ".join(documents.get(d, {}).get(lang, d) for d in scheme["documents"])
        steps = " ".join(f"{i + 1}. {s}" for i, s in enumerate(scheme["steps"][lang]))
        lbl = {
            "en": ("Benefit", "Who can apply", "Documents needed", "How to apply", "Official link"),
            "hi": ("लाभ", "कौन आवेदन कर सकता है", "ज़रूरी कागज़", "आवेदन कैसे करें", "आधिकारिक लिंक"),
        }[lang]
        base = f"{name} ({other}; {aliases}) [{level}]"
        sections = {
            "overview": f"{base}\n{desc}\n{lbl[0]}: {benefit}\n{lbl[4]}: {scheme['apply_url']}",
            "eligibility": f"{base}\n{lbl[1]}: {rules}\n{desc}",
            "documents": f"{base}\n{lbl[2]}: {docs}",
            "steps": f"{base}\n{lbl[3]}: {steps}\n{lbl[4]}: {scheme['apply_url']}",
        }
        for section, text in sections.items():
            chunks.append({
                "id": f"{scheme['id']}::{section}::{lang}",
                "text": text,
                "metadata": {"scheme_id": scheme["id"], "section": section, "lang": lang, "apply_url": scheme["apply_url"]},
            })
    return chunks


def all_chunks(schemes: list[dict[str, Any]], documents: dict[str, dict[str, str]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for s in schemes:
        out.extend(scheme_chunks(s, documents))
    return out
