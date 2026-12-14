"""Classify every applicable scheme as eligible / almost / unknown / not_eligible (PRD 8.3).

Status precedence (documented in DECISIONS.md):
  1. two or more rules FAIL           -> not_eligible (hidden)
  2. otherwise any rule UNKNOWN       -> unknown (needs more info)
  3. otherwise exactly one rule FAILS -> almost (that rule is shown)
  4. otherwise                        -> eligible
An 'unknown' scheme that already has one failed rule can at best become
'almost'; it is kept out of the "need more info" list and the follow-up scoring.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from app.engine.rules import Outcome, eval_node, top_level_units


@dataclass
class SchemeResult:
    scheme_id: str
    status: str  # eligible | almost | unknown | not_eligible
    passed: list[dict[str, Any]] = field(default_factory=list)
    failed: list[dict[str, Any]] = field(default_factory=list)
    unknown: list[dict[str, Any]] = field(default_factory=list)
    missing_fields: set[str] = field(default_factory=set)

    @property
    def could_be_eligible(self) -> bool:
        return self.status == "unknown" and not self.failed


def classify(scheme: dict[str, Any], profile: dict[str, Any]) -> SchemeResult:
    units = top_level_units(scheme["eligibility"])
    res = SchemeResult(scheme_id=scheme["id"], status="eligible")
    for unit in units:
        r = eval_node(unit, profile)
        if r.outcome is Outcome.PASS:
            res.passed.append(unit)
        elif r.outcome is Outcome.FAIL:
            res.failed.append(unit)
        else:
            res.unknown.append(unit)
            res.missing_fields |= r.missing
    if len(res.failed) >= 2:
        res.status = "not_eligible"
    elif res.unknown:
        res.status = "unknown"
    elif len(res.failed) == 1:
        res.status = "almost"
    else:
        res.status = "eligible"
    return res


@dataclass
class MatchResults:
    eligible: list[SchemeResult] = field(default_factory=list)
    almost: list[SchemeResult] = field(default_factory=list)
    unknown: list[SchemeResult] = field(default_factory=list)
    not_eligible: list[SchemeResult] = field(default_factory=list)

    def by_id(self) -> dict[str, SchemeResult]:
        out: dict[str, SchemeResult] = {}
        for bucket in (self.eligible, self.almost, self.unknown, self.not_eligible):
            for r in bucket:
                out[r.scheme_id] = r
        return out


def match_all(schemes: list[dict[str, Any]], profile: dict[str, Any],
              value_of: Optional[dict[str, int]] = None) -> MatchResults:
    """Run the rule engine over all schemes. Eligible schemes are sorted by benefit value (desc), then name."""
    out = MatchResults()
    for s in schemes:
        r = classify(s, profile)
        getattr(out, r.status).append(r)
    values = value_of or {s["id"]: (s.get("benefit_value_inr") or 0) for s in schemes}
    out.eligible.sort(key=lambda r: (-values.get(r.scheme_id, 0), r.scheme_id))
    out.almost.sort(key=lambda r: (-values.get(r.scheme_id, 0), r.scheme_id))
    out.unknown.sort(key=lambda r: (len(r.missing_fields), r.scheme_id))
    return out
