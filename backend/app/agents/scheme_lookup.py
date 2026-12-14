"""Find which known schemes a message mentions, and detect scheme-like names we do NOT know.

Detecting unknown names is a key part of hallucination prevention: Sahay
refuses to talk about a scheme that is not in its verified database.
"""
from __future__ import annotations

import re
from typing import Any, Optional

STOP = {"pm", "pradhan", "mantri", "yojana", "scheme", "mukhyamantri", "the", "of", "for", "and", "national",
        "प्रधानमंत्री", "योजना", "मुख्यमंत्री", "up", "uttar", "pradesh", "india", "card", "abhiyan"}

GENERIC_SCHEME_WORDS = r"(yojana|yojna|scheme|abhiyan|mission|योजना|अभियान|मिशन)"


def _norm(s: str) -> str:
    s = s.lower()
    s = re.sub(r"[-_/(),.\"'’]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def scheme_keys(scheme: dict[str, Any]) -> list[str]:
    keys = [scheme["name"]["en"], scheme["name"]["hi"], scheme["id"].replace("_", " "), *scheme.get("aliases", [])]
    return [_norm(k) for k in keys if k]


def mentioned_schemes(text: str, schemes: list[dict[str, Any]]) -> list[str]:
    """Return ids of schemes whose name/alias appears in the text (longest match first)."""
    t = " " + _norm(text) + " "
    hits: list[tuple[int, str]] = []
    for s in schemes:
        best = 0
        for k in scheme_keys(s):
            if len(k) < 3 or k in STOP or k.isdigit():
                continue
            if (" " + k + " ") in t or (len(k) >= 6 and k in t):
                best = max(best, len(k))
        if best:
            hits.append((best, s["id"]))
    hits.sort(key=lambda x: -x[0])
    # drop weak duplicates: keep ids whose matched key is at least 60% as long as the best
    if not hits:
        return []
    top = hits[0][0]
    return [sid for ln, sid in hits if ln >= 0.6 * top]


def unknown_scheme_name(text: str, schemes: list[dict[str, Any]]) -> Optional[str]:
    """If the text names a scheme-like thing ('XYZ Yojana') that matches no known scheme, return that name."""
    if mentioned_schemes(text, schemes):
        return None
    m = re.search(r"((?:[\wऀ-ॿ\-]+\s+){1,5})" + GENERIC_SCHEME_WORDS, text, flags=re.IGNORECASE)
    if not m:
        return None
    words = [w for w in m.group(1).split() if w.lower() not in {"kya", "ki", "ka", "ke", "the", "about", "is", "what", "tell", "me", "mujhe",
                                                                 "is", "iss", "us", "uss", "batao", "bataiye", "kaun", "si", "kaunsi", "which",
                                                                 "koi", "any", "a", "an", "kya", "hai", "में", "की", "के", "का", "क्या", "बताइए", "कोई"}]
    if not words:
        return None
    # generic phrases such as "sarkari yojana", "government scheme", "kaunsi yojana" are not names
    if all(w.lower() in {"sarkari", "government", "govt", "central", "state", "new", "naya", "nayi", "सरकारी", "नई", "my", "meri", "mere", "these", "those", "in", "inn", "is", "iss", "sab", "all", "kis", "for", "me", "mein", "liye", "जो", "किस"} for w in words):
        return None
    name = " ".join(words + [m.group(2)])
    return name.strip()
