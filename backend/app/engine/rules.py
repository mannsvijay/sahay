"""Deterministic rule evaluator (PRD 8.3).

The LLM never decides eligibility: rules are structured JSON checked here by
plain Python, so results are reproducible, testable and explainable.

Three-valued logic: every rule evaluates to PASS, FAIL or UNKNOWN (a needed
profile field is null).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Union

RuleNode = dict[str, Any]


class Outcome(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    UNKNOWN = "unknown"


OPS = ("eq", "neq", "in", "not_in", "gt", "gte", "lt", "lte", "is_true", "is_false")


def is_leaf(node: RuleNode) -> bool:
    return "field" in node


def group_items(node: RuleNode) -> tuple[str, list[RuleNode]]:
    """Return ('all'|'any', children) for a group node. Ignores keys set to None."""
    if node.get("all") is not None:
        return "all", node["all"]
    if node.get("any") is not None:
        return "any", node["any"]
    raise ValueError(f"not a rule group: {node!r}")


def eval_leaf(rule: RuleNode, profile: dict[str, Any]) -> Outcome:
    """Evaluate one ``{field, op, value}`` rule against a profile."""
    op = rule["op"]
    if op not in OPS:
        raise ValueError(f"unknown operator {op}")
    actual = profile.get(rule["field"])
    if actual is None:
        return Outcome.UNKNOWN
    expected = rule.get("value")
    if op == "eq":
        ok = actual == expected
    elif op == "neq":
        ok = actual != expected
    elif op == "in":
        ok = actual in expected
    elif op == "not_in":
        ok = actual not in expected
    elif op == "is_true":
        ok = actual is True
    elif op == "is_false":
        ok = actual is False
    else:
        if isinstance(actual, bool) or not isinstance(actual, (int, float)):
            return Outcome.FAIL
        if op == "gt":
            ok = actual > expected
        elif op == "gte":
            ok = actual >= expected
        elif op == "lt":
            ok = actual < expected
        else:  # lte
            ok = actual <= expected
    return Outcome.PASS if ok else Outcome.FAIL


@dataclass
class NodeResult:
    outcome: Outcome
    missing: set[str] = field(default_factory=set)


def eval_node(node: RuleNode, profile: dict[str, Any]) -> NodeResult:
    """Evaluate a leaf or a (nested) all/any group with three-valued logic."""
    if is_leaf(node):
        out = eval_leaf(node, profile)
        return NodeResult(out, {node["field"]} if out is Outcome.UNKNOWN else set())
    kind, children = group_items(node)
    results = [eval_node(c, profile) for c in children]
    missing: set[str] = set()
    for r in results:
        missing |= r.missing
    if kind == "all":
        if any(r.outcome is Outcome.FAIL for r in results):
            return NodeResult(Outcome.FAIL)
        if any(r.outcome is Outcome.UNKNOWN for r in results):
            return NodeResult(Outcome.UNKNOWN, missing)
        return NodeResult(Outcome.PASS)
    # any
    if any(r.outcome is Outcome.PASS for r in results):
        return NodeResult(Outcome.PASS)
    if any(r.outcome is Outcome.UNKNOWN for r in results):
        # only fields of children that are still undecided matter
        miss: set[str] = set()
        for r in results:
            if r.outcome is Outcome.UNKNOWN:
                miss |= r.missing
        return NodeResult(Outcome.UNKNOWN, miss)
    return NodeResult(Outcome.FAIL)


def top_level_units(root: RuleNode) -> list[RuleNode]:
    """Split the eligibility tree into the 'rules' that are counted for almost-eligible.

    The root ``all`` group is flattened (nested ``all`` groups are flattened too);
    each ``any`` group counts as one rule. A root ``any`` group is one rule.
    """
    if is_leaf(root):
        return [root]
    kind, children = group_items(root)
    if kind == "any":
        return [root]
    units: list[RuleNode] = []
    for c in children:
        if not is_leaf(c) and group_items(c)[0] == "all":
            units.extend(top_level_units(c))
        else:
            units.append(c)
    return units


def fields_in(node: RuleNode) -> set[str]:
    """All profile fields referenced by a rule tree."""
    if is_leaf(node):
        return {node["field"]}
    out: set[str] = set()
    for c in group_items(node)[1]:
        out |= fields_in(c)
    return out


def validate_tree(node: Union[RuleNode, Any], valid_fields: set[str]) -> list[str]:
    """Return a list of human-readable problems with a rule tree (empty if valid)."""
    errors: list[str] = []
    if not isinstance(node, dict):
        return [f"rule node is not an object: {node!r}"]
    if is_leaf(node):
        if node["field"] not in valid_fields:
            errors.append(f"unknown field '{node['field']}'")
        if node.get("op") not in OPS:
            errors.append(f"unknown op '{node.get('op')}'")
        if node.get("op") in ("in", "not_in") and not isinstance(node.get("value"), list):
            errors.append(f"op {node['op']} on '{node['field']}' needs a list")
        return errors
    keys = [k for k in ("all", "any") if node.get(k) is not None]
    if len(keys) != 1:
        return [f"group must have exactly one of all/any: {node!r}"]
    for c in node[keys[0]]:
        errors.extend(validate_tree(c, valid_fields))
    return errors
