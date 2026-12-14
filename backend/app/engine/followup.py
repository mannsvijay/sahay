"""Smart follow-up selection (PRD 7.4): greedy information gain.

PRD score(f) = number of schemes whose status is 'unknown' ONLY because f is missing.
Sahay uses a smooth generalisation of it as the primary score:
    gain(f) = sum over still-possible unknown schemes that need f of 1 / |missing fields of that scheme|
which equals the PRD count when every unknown scheme misses exactly one field,
but also gives credit to schemes that need two answers (e.g. PM-KISAN needs both
"income tax?" and "government employee?"), so they are not starved. The PRD
count and the plain number of schemes needing f break ties. Critical fields
(state, age, annual_income, occupation) are always asked first.
"""
from __future__ import annotations

from typing import Iterable, Optional

from app.engine.matcher import MatchResults
from app.models.schemas import CRITICAL_FIELDS


def field_scores(results: MatchResults) -> dict[str, tuple[int, int]]:
    """PRD score per field: (schemes unknown only because of f, schemes that need f at all)."""
    scores: dict[str, list[int]] = {}
    for r in results.unknown:
        if not r.could_be_eligible:
            continue
        for f in r.missing_fields:
            s = scores.setdefault(f, [0, 0])
            s[1] += 1
            if r.missing_fields == {f}:
                s[0] += 1
    return {f: (v[0], v[1]) for f, v in scores.items()}


def field_gain(results: MatchResults) -> dict[str, float]:
    """Expected number of schemes resolved by asking f (fractional credit)."""
    gain: dict[str, float] = {}
    for r in results.unknown:
        if not r.could_be_eligible or not r.missing_fields:
            continue
        share = 1.0 / len(r.missing_fields)
        for f in r.missing_fields:
            gain[f] = gain.get(f, 0.0) + share
    return gain


def select_followup(results: MatchResults, profile: dict, asked: Iterable[str] = (),
                    critical: tuple[str, ...] = CRITICAL_FIELDS) -> Optional[str]:
    """Return the next profile field to ask about, or None if nothing useful is left."""
    asked = set(asked)
    for f in critical:
        if profile.get(f) is None and f not in asked:
            return f
    scores = field_scores(results)
    gain = field_gain(results)
    candidates = [(round(gain.get(f, 0.0), 6), sc, f) for f, sc in scores.items() if profile.get(f) is None and f not in asked]
    if not candidates:
        return None
    # highest gain, then PRD score, then number of schemes, then alphabetical for determinism
    candidates.sort(key=lambda x: (-x[0], -x[1][0], -x[1][1], x[2]))
    g, sc, best = candidates[0]
    if g <= 0:
        return None
    return best
