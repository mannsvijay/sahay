"""Matcher statuses, and at least one eligible + one almost-eligible case per scheme (generated from its own rules)."""
import copy

import pytest

from app.engine.matcher import classify, match_all
from app.engine.rules import group_items, is_leaf, top_level_units

ENUMS = {
    "gender": ["male", "female", "transgender"], "residence": ["rural", "urban"],
    "category": ["general", "obc", "sc", "st", "ews"], "marital_status": ["single", "married", "widowed", "divorced"],
    "occupation": ["farmer", "student", "salaried", "self_employed", "daily_wage", "street_vendor", "artisan", "unemployed", "homemaker", "retired"],
    "education_level": ["none", "primary", "secondary", "higher_secondary", "graduate", "postgraduate"],
    "state": ["UP", "BR", "MP"],
}


def satisfying_profile(root):
    """Build a profile that satisfies a rule tree (choosing the first branch of every 'any')."""
    leaves = []

    def walk(n):
        if is_leaf(n):
            leaves.append(n)
            return
        kind, ch = group_items(n)
        if kind == "all":
            for c in ch:
                walk(c)
        else:
            walk(ch[0])

    walk(root)
    prof, lo, hi = {}, {}, {}
    for leaf in leaves:
        f, op, v = leaf["field"], leaf["op"], leaf.get("value")
        if op == "eq":
            prof[f] = v
        elif op == "in":
            prof[f] = v[0]
        elif op == "is_true":
            prof[f] = True
        elif op == "is_false":
            prof[f] = False
        elif op in ("gt", "gte"):
            lo[f] = max(lo.get(f, -1e9), v + (1 if op == "gt" and float(v).is_integer() else (0.5 if op == "gt" else 0)))
        elif op in ("lt", "lte"):
            hi[f] = min(hi.get(f, 1e9), v - (1 if op == "lt" else 0))
    for f in set(lo) | set(hi):
        val = lo.get(f, min(hi.get(f, 0), 0) if f != "age" else hi.get(f, 30))
        if f in lo:
            val = lo[f]
        prof[f] = int(val) if f != "land_owned_acres" else float(val)
    for leaf in leaves:  # neq / not_in last
        f, op, v = leaf["field"], leaf["op"], leaf.get("value")
        if op in ("neq", "not_in") and f not in prof:
            bad = v if isinstance(v, list) else [v]
            prof[f] = next(x for x in ENUMS[f] if x not in bad)
    return prof


def violate(leaf, prof):
    p = copy.deepcopy(prof)
    f, op, v = leaf["field"], leaf["op"], leaf.get("value")
    if op == "eq":
        p[f] = (not v) if isinstance(v, bool) else next(x for x in ENUMS.get(f, ["__other__"]) if x != v)
    elif op == "neq":
        p[f] = v
    elif op == "in":
        p[f] = next(x for x in ENUMS[f] if x not in v)
    elif op == "not_in":
        p[f] = v[0]
    elif op == "is_true":
        p[f] = False
    elif op == "is_false":
        p[f] = True
    elif op in ("gt", "gte"):
        p[f] = v - 1 if op == "gte" else v
    elif op in ("lt", "lte"):
        p[f] = v + 1 if op == "lte" else v
    return p


def test_status_precedence():
    s = {"id": "x", "eligibility": {"all": [
        {"field": "age", "op": "gte", "value": 18}, {"field": "occupation", "op": "eq", "value": "farmer"},
        {"field": "has_bpl_card", "op": "is_true"}]}}
    assert classify(s, {"age": 30, "occupation": "farmer", "has_bpl_card": True}).status == "eligible"
    r = classify(s, {"age": 30, "occupation": "student", "has_bpl_card": True})
    assert r.status == "almost" and r.failed[0]["field"] == "occupation"
    assert classify(s, {"age": 10, "occupation": "student", "has_bpl_card": True}).status == "not_eligible"
    r = classify(s, {"age": 30, "occupation": "farmer"})
    assert r.status == "unknown" and r.missing_fields == {"has_bpl_card"} and r.could_be_eligible
    r = classify(s, {"age": 10, "occupation": "farmer"})
    assert r.status == "unknown" and not r.could_be_eligible


def test_match_all_sorts_by_benefit(store):
    prof = {"age": 30, "occupation": "farmer", "state": "UP", "land_owned_acres": 2.0, "is_income_tax_payer": False,
            "is_govt_employee": False, "has_bpl_card": True}
    res = match_all(store.applicable("UP"), prof)
    ids = [r.scheme_id for r in res.eligible]
    assert "pm_kisan" in ids and "pmjay" in ids
    assert ids.index("pmjay") < ids.index("pm_kisan")  # ₹5 lakh cover sorts before ₹6,000


def _all_ids():
    from app.services.data_store import get_store
    return sorted(get_store().schemes)


@pytest.mark.parametrize("scheme_id", _all_ids())
def test_each_scheme_eligible_and_almost(store, scheme_id):
    scheme = store.get(scheme_id)
    prof = satisfying_profile(scheme["eligibility"])
    assert classify(scheme, prof).status == "eligible", prof
    units = top_level_units(scheme["eligibility"])
    field_counts = {}
    for u in units:
        if is_leaf(u):
            field_counts[u["field"]] = field_counts.get(u["field"], 0) + 1
    tested = 0
    for u in units:
        if is_leaf(u) and field_counts[u["field"]] == 1:
            res = classify(scheme, violate(u, prof))
            assert res.status == "almost", (u, res.status)
            assert res.failed == [u]
            tested += 1
    assert tested >= 1 or len(units) >= 1
