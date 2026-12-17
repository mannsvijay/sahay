"""Tier-2 catalog: schemes Sahay knows about but does NOT rule-check."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

CATALOG_DIR = Path(__file__).resolve().parent / "data" / "catalog"
CHUNK = 1200


@lru_cache(maxsize=1)
def load_catalog() -> tuple[dict, ...]:
    return tuple(json.loads(p.read_text(encoding="utf-8")) for p in sorted(CATALOG_DIR.glob("*.json")))


def by_id(scheme_id: str) -> dict | None:
    return next((s for s in load_catalog() if s["id"] == scheme_id), None)


def _get(profile, field):
    return profile.get(field) if isinstance(profile, dict) else getattr(profile, field, None)


def _interests(profile) -> set[str]:
    """Map the profile to catalog categories. Relevance only, never eligibility."""
    want: set[str] = set()
    occ = str(_get(profile, "occupation") or "").lower()
    for key, cats in {"farm": {"agriculture"}, "student": {"education"}, "vendor": {"business"},
                      "self": {"business"}, "artisan": {"business", "employment"},
                      "wage": {"employment"}, "unemploy": {"employment"}}.items():
        if key in occ:
            want |= cats
    age = _get(profile, "age")
    if isinstance(age, (int, float)) and age >= 60:
        want.add("pension")
    if str(_get(profile, "gender") or "").lower() in {"female", "f", "woman"}:
        want.add("women_child")
    if _get(profile, "disability"):  # rename if your PROFILE_FIELDS uses another name
        want.add("disability")
    if str(_get(profile, "caste") or "").lower() in {"sc", "st", "obc", "minority"}:
        want.add("social_welfare")
    if _get(profile, "owns_pucca_house") is False:
        want.add("housing")
    return want


def suggest(profile, limit: int = 5) -> list[dict]:
    state = str(_get(profile, "state") or "").lower()
    want = _interests(profile)
    if not want:
        return []
    scored = []
    for s in load_catalog():
        if s["level"] == "state" and (s.get("state") or "").lower() != state:
            continue
        overlap = want & set(s.get("categories", []))
        if overlap:
            scored.append((2 * len(overlap) + (s["level"] == "state"), s["name"]["en"], s))
    scored.sort(key=lambda t: (-t[0], t[1]))
    return [s for *_, s in scored[:limit]]


def rag_chunks():
    for s in load_catalog():
        for lang, secs in s.get("sections", {}).items():
            name = s["name"].get(lang) or s["name"]["en"]
            for key, text in secs.items():
                for i in range(0, len(text), CHUNK):
                    yield {"id": f"{s['id']}:{lang}:{key}:{i // CHUNK}", "scheme_id": s["id"],
                           "lang": lang, "section": key, "tier": "catalog",
                           "text": f"{name} - {key.replace('_', ' ')}\n{text[i:i + CHUNK]}",
                           "source_url": s["source_url"]}


def known_names() -> set[str]:
    return {n for s in load_catalog() for n in s["name"].values() if n}