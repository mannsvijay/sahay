"""Language detection: Devanagari script -> hi, Roman Hindi -> hinglish, else en.

Code first; the small LLM is only consulted when the code is unsure and there
is no previous language for the session.
"""
from __future__ import annotations

import re
from typing import Optional

HINGLISH_MARKERS = {
    "hai", "hain", "hoon", "hu", "hun", "mein", "main", "mai", "mera", "meri", "mere", "kya", "kaise", "kaun", "kitna",
    "kitni", "nahi", "nahin", "saal", "sal", "aur", "bhi", "ka", "ki", "ke", "ko", "se", "par", "yojana", "yojanaon",
    "kisan", "zameen", "jameen", "bachche", "bacche", "kamai", "aap", "aapka", "hamara", "humara", "ghar", "gaon",
    "chahiye", "milega", "milegi", "batao", "bataiye", "kagaz", "kaam", "naukri", "hazar", "lakh", "vidhwa", "beti",
    "beta", "raha", "rahi", "karta", "karti", "rehta", "rehti", "wala", "wali", "abhi", "kab", "kahan", "kyun", "haan",
    "ji", "sarkari", "paisa", "paise", "mahina", "mahine", "padhai", "liye",
}
EN_MARKERS = {"i", "am", "my", "the", "is", "are", "what", "how", "which", "have", "and", "years", "old", "for", "scheme", "schemes", "documents", "apply", "income", "live", "work"}


def detect_by_code(text: str) -> Optional[str]:
    """Return 'hi' / 'hinglish' / 'en', or None when the text is too short or ambiguous."""
    letters = re.findall(r"[A-Za-zऀ-ॿ]", text)
    if not letters:
        return None
    dev = sum(1 for c in letters if "ऀ" <= c <= "ॿ")
    if dev / len(letters) >= 0.3:
        return "hi"
    words = re.findall(r"[a-zA-Z']+", text.lower())
    if not words:
        return None
    hing = sum(1 for w in words if w in HINGLISH_MARKERS)
    eng = sum(1 for w in words if w in EN_MARKERS)
    if len(words) <= 2 and hing == 0 and eng == 0:
        return None
    if (hing >= 2 and hing >= eng) or (hing >= 1 and eng == 0):
        return "hinglish"
    if eng >= 1 or len(words) >= 3:
        return "en"
    return None


def detect_language(text: str, previous: Optional[str] = None) -> tuple[Optional[str], bool]:
    """Return (language or None, confident). None means 'ask the LLM / keep previous'."""
    lang = detect_by_code(text)
    words = re.findall(r"[A-Za-z']+", text)
    # very short Roman-script replies ("UP", "45", "checklist do") keep the session language
    if lang in ("en", "hinglish") and previous and len(words) <= 3:
        return previous, True
    if lang is not None:
        return lang, True
    return previous, previous is not None
