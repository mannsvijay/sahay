"""Merged, de-duplicated document checklist across eligible schemes (PRD 5.1, FR7)."""
from __future__ import annotations

from typing import Any


def build_checklist(scheme_ids: list[str], schemes: dict[str, dict[str, Any]],
                    documents: dict[str, dict[str, str]], lang: str) -> list[dict[str, Any]]:
    """Return one entry per unique document, most widely needed first.

    Each entry: {id, name, tip, schemes: [scheme names], count}.
    """
    key = "hi" if lang == "hi" else "en"
    order: list[str] = []
    needed_by: dict[str, list[str]] = {}
    for sid in scheme_ids:
        s = schemes.get(sid)
        if not s:
            continue
        for doc in s["documents"]:
            if doc not in needed_by:
                needed_by[doc] = []
                order.append(doc)
            name = s["name"][key]
            if name not in needed_by[doc]:
                needed_by[doc].append(name)
    first_seen = {d: i for i, d in enumerate(order)}
    order.sort(key=lambda d: (-len(needed_by[d]), first_seen[d]))
    out = []
    for d in order:
        meta = documents.get(d, {})
        out.append({
            "id": d,
            "name": meta.get(key, d),
            "tip": meta.get("tip_hi" if key == "hi" else "tip_en", ""),
            "schemes": needed_by[d],
            "count": len(needed_by[d]),
        })
    return out
