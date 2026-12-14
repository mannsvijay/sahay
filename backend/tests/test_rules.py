"""Rule evaluator: at least three cases per operator, plus groups and unknowns."""
import pytest

from app.engine.rules import Outcome, eval_leaf, eval_node, fields_in, top_level_units, validate_tree


def R(field, op, value=None):
    d = {"field": field, "op": op}
    if op not in ("is_true", "is_false"):
        d["value"] = value
    return d


P = {"age": 45, "occupation": "farmer", "annual_income": 80000, "has_bpl_card": True, "is_income_tax_payer": False,
     "land_owned_acres": 2.0, "category": "sc", "gender": "female"}

CASES = [
    # eq
    (R("occupation", "eq", "farmer"), P, Outcome.PASS),
    (R("occupation", "eq", "student"), P, Outcome.FAIL),
    (R("is_income_tax_payer", "eq", False), P, Outcome.PASS),
    (R("occupation", "eq", "farmer"), {}, Outcome.UNKNOWN),
    # neq
    (R("occupation", "neq", "salaried"), P, Outcome.PASS),
    (R("occupation", "neq", "farmer"), P, Outcome.FAIL),
    (R("occupation", "neq", "farmer"), {"occupation": None}, Outcome.UNKNOWN),
    # in
    (R("category", "in", ["sc", "st"]), P, Outcome.PASS),
    (R("category", "in", ["obc", "general"]), P, Outcome.FAIL),
    (R("category", "in", ["sc"]), {}, Outcome.UNKNOWN),
    # not_in
    (R("category", "not_in", ["general"]), P, Outcome.PASS),
    (R("category", "not_in", ["sc", "st"]), P, Outcome.FAIL),
    (R("category", "not_in", ["sc"]), {}, Outcome.UNKNOWN),
    # gt
    (R("land_owned_acres", "gt", 0), P, Outcome.PASS),
    (R("land_owned_acres", "gt", 2), P, Outcome.FAIL),
    (R("land_owned_acres", "gt", 0), {"land_owned_acres": 0.0}, Outcome.FAIL),
    # gte
    (R("age", "gte", 45), P, Outcome.PASS),
    (R("age", "gte", 46), P, Outcome.FAIL),
    (R("age", "gte", 18), {}, Outcome.UNKNOWN),
    # lt
    (R("annual_income", "lt", 80001), P, Outcome.PASS),
    (R("annual_income", "lt", 80000), P, Outcome.FAIL),
    (R("annual_income", "lt", 10), {"annual_income": 0}, Outcome.PASS),
    # lte
    (R("annual_income", "lte", 80000), P, Outcome.PASS),
    (R("annual_income", "lte", 79999), P, Outcome.FAIL),
    (R("age", "lte", 40), {"age": None}, Outcome.UNKNOWN),
    # is_true
    (R("has_bpl_card", "is_true"), P, Outcome.PASS),
    (R("is_income_tax_payer", "is_true"), P, Outcome.FAIL),
    (R("has_bpl_card", "is_true"), {}, Outcome.UNKNOWN),
    # is_false
    (R("is_income_tax_payer", "is_false"), P, Outcome.PASS),
    (R("has_bpl_card", "is_false"), P, Outcome.FAIL),
    (R("owns_pucca_house", "is_false"), {}, Outcome.UNKNOWN),
]


@pytest.mark.parametrize("rule,profile,expected", CASES)
def test_operator_cases(rule, profile, expected):
    assert eval_leaf(rule, profile) is expected


def test_every_operator_has_three_cases():
    from collections import Counter
    counts = Counter(r["op"] for r, _, _ in CASES)
    for op in ("eq", "neq", "in", "not_in", "gt", "gte", "lt", "lte", "is_true", "is_false"):
        assert counts[op] >= 3, op


def test_numeric_op_on_bool_fails_safely():
    assert eval_leaf(R("age", "gte", 1), {"age": True}) is Outcome.FAIL


def test_unknown_operator_raises():
    with pytest.raises(ValueError):
        eval_leaf({"field": "age", "op": "between", "value": 3}, P)


def test_all_group():
    g = {"all": [R("age", "gte", 18), R("occupation", "eq", "farmer")]}
    assert eval_node(g, P).outcome is Outcome.PASS
    assert eval_node(g, {"age": 10, "occupation": "farmer"}).outcome is Outcome.FAIL
    r = eval_node(g, {"age": 30})
    assert r.outcome is Outcome.UNKNOWN and r.missing == {"occupation"}


def test_all_group_fail_beats_unknown():
    g = {"all": [R("age", "gte", 18), R("occupation", "eq", "farmer")]}
    assert eval_node(g, {"age": 10}).outcome is Outcome.FAIL


def test_any_group():
    g = {"any": [R("age", "gte", 70), R("has_bpl_card", "is_true")]}
    assert eval_node(g, {"age": 75}).outcome is Outcome.PASS  # one pass is enough even with unknown
    assert eval_node(g, {"age": 30, "has_bpl_card": False}).outcome is Outcome.FAIL
    r = eval_node(g, {"age": 30})
    assert r.outcome is Outcome.UNKNOWN and r.missing == {"has_bpl_card"}


def test_nested_groups():
    g = {"all": [R("state", "eq", "UP"), {"any": [
        {"all": [R("residence", "eq", "rural"), R("annual_income", "lte", 46080)]},
        {"all": [R("residence", "eq", "urban"), R("annual_income", "lte", 56460)]}]}]}
    assert eval_node(g, {"state": "UP", "residence": "urban", "annual_income": 50000}).outcome is Outcome.PASS
    assert eval_node(g, {"state": "UP", "residence": "rural", "annual_income": 50000}).outcome is Outcome.FAIL
    r = eval_node(g, {"state": "UP", "annual_income": 50000})
    assert r.outcome is Outcome.UNKNOWN and "residence" in r.missing


def test_top_level_units_flatten_all_and_keep_any():
    g = {"all": [R("a" if False else "age", "gte", 1), {"all": [R("gender", "eq", "female")]}, {"any": [R("age", "gte", 70)]}]}
    units = top_level_units(g)
    assert len(units) == 3 and "any" in units[2]


def test_fields_in_and_validate():
    g = {"all": [R("age", "gte", 1), {"any": [R("gender", "eq", "female"), R("category", "in", ["sc"])]}]}
    assert fields_in(g) == {"age", "gender", "category"}
    assert validate_tree(g, {"age", "gender", "category"}) == []
    assert validate_tree({"all": [R("height", "gt", 1)]}, {"age"})
    assert validate_tree({"all": [{"field": "category", "op": "in", "value": "sc"}]}, {"category"})
