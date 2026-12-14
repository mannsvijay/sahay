"""Backend reply text: loads ``agents/prompts/phrases.json`` and renders rules,
facts, follow-up questions and replies in en / hi / hinglish.

All user-facing backend text lives in the JSON file, not in code.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

from app.engine.rules import Outcome, eval_node, group_items, is_leaf
from app.models.schemas import STATES

PHRASES_PATH = Path(__file__).resolve().parent.parent / "agents" / "prompts" / "phrases.json"


@lru_cache
def phrases() -> dict[str, Any]:
    return json.loads(PHRASES_PATH.read_text(encoding="utf-8"))


def L(lang: str) -> str:
    """Normalise a language code to one of en / hi / hinglish."""
    return lang if lang in ("en", "hi", "hinglish") else "en"


def t(key: str, lang: str, **kw: Any) -> str:
    entry = phrases()["replies"][key]
    text = entry[L(lang)]
    return text.format(**kw) if kw else text


def disclaimer(lang: str) -> str:
    return phrases()["disclaimer"][L(lang)]


def fmt_inr(n: float) -> str:
    """Format a rupee amount with Indian digit grouping: 250000 -> ₹2,50,000."""
    n = int(round(n))
    s = str(abs(n))
    if len(s) > 3:
        head, tail = s[:-3], s[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        s = ",".join(groups) + "," + tail
    return ("-" if n < 0 else "") + "₹" + s


def fmt_num(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else f"{x:.2f}".rstrip("0").rstrip(".")


def state_name(code: str, lang: str) -> str:
    en, hi, _ = STATES.get(code, (code, code, ()))
    return hi if L(lang) == "hi" else en


def field_label(field: str, lang: str) -> str:
    return phrases()["fields"][field][L(lang)]


def value_label(field: str, value: Any, lang: str) -> str:
    """Human label for a profile value."""
    lang = L(lang)
    if value is None:
        return "—"
    if field == "state":
        return state_name(str(value), lang)
    if field == "annual_income":
        return fmt_inr(value)
    if field == "land_owned_acres":
        return fmt_num(value) + (" एकड़" if lang == "hi" else " acre")
    if field == "disability_percent":
        return f"{value}%"
    if isinstance(value, bool):
        yn = phrases()["yesno"][0 if value else 1]
        return {"en": yn[1], "hi": yn[2], "hinglish": yn[3]}[lang]
    vals = phrases()["values"].get(field, {})
    if isinstance(value, str) and value in vals:
        return vals[value][lang]
    return str(value)


def _rule_value_label(field: str, value: Any, lang: str) -> str:
    if isinstance(value, list):
        return ", ".join(_rule_value_label(field, v, lang) for v in value)
    if field == "annual_income":
        return fmt_inr(value)
    if field == "age":
        return f"{value}" + (" वर्ष" if L(lang) == "hi" else (" saal" if L(lang) == "hinglish" else " years"))
    return value_label(field, value, lang)


def requirement(node: dict[str, Any], lang: str) -> str:
    """Plain-language statement of what a rule (or rule group) requires."""
    lang = L(lang)
    p = phrases()
    if not is_leaf(node):
        kind, children = group_items(node)
        parts = [requirement(c, lang) for c in children]
        if kind == "any":
            return p["any_group"][lang].format(v=p["or"][lang].join(parts))
        return p["and"][lang].join(parts)
    f, op, v = node["field"], node["op"], node.get("value")
    if op in ("is_true", "is_false") or isinstance(v, bool):
        truth = (op == "is_true") or (op == "eq" and v is True) or (op == "neq" and v is False)
        return p["req_bool"][f]["true" if truth else "false"][lang]
    return p["req_ops"][op][lang].format(label=field_label(f, lang), v=_rule_value_label(f, v, lang))


def fact(node: dict[str, Any], profile: dict[str, Any], lang: str) -> str:
    """A short true statement about the user that explains why a passed rule passed."""
    lang = L(lang)
    p = phrases()
    if not is_leaf(node):
        kind, children = group_items(node)
        passed = [c for c in children if eval_node(c, profile).outcome is Outcome.PASS]
        if kind == "any":
            return fact(passed[0], profile, lang) if passed else requirement(node, lang)
        return p["and"][lang].join(fact(c, profile, lang) for c in passed)
    f = node["field"]
    actual = profile.get(f)
    if isinstance(actual, bool):
        return p["bool_facts"][f]["true" if actual else "false"][lang]
    tmpl = p["facts"].get(f)
    if not tmpl:
        return requirement(node, lang)
    if f in ("annual_income",):
        v = fmt_inr(actual)
    elif f in ("land_owned_acres",):
        v = fmt_num(actual)
    elif f in ("age", "num_children", "disability_percent"):
        v = str(actual)
    else:
        v = value_label(f, actual, lang)
    return tmpl[lang].format(v=v)


def why_line(passed_rules: list[dict[str, Any]], profile: dict[str, Any], lang: str, limit: int = 3) -> str:
    """Template 'why you qualify' sentence from the most informative passed rules."""
    lang = L(lang)
    # skip the state rule (obvious) unless it is the only one
    rules = [r for r in passed_rules if not (is_leaf(r) and r["field"] == "state")] or passed_rules
    facts: list[str] = []
    for r in rules:
        s = fact(r, profile, lang)
        if s not in facts:
            facts.append(s)
        if len(facts) >= limit:
            break
    if not facts:
        return ""
    joiner = phrases()["and"][lang]
    body = ", ".join(facts[:-1]) + (joiner + facts[-1] if len(facts) > 1 else facts[-1])
    prefix = {"en": "You qualify because ", "hi": "आप पात्र हैं क्योंकि ", "hinglish": "Aap paatr hain kyunki "}[lang]
    end = "।" if lang == "hi" else "."
    return prefix + body + end


def question(field: str, lang: str) -> str:
    return phrases()["questions"][field][L(lang)]


def chips(field: str, lang: str) -> list[dict[str, str]]:
    lang = L(lang)
    idx = {"en": 1, "hi": 2, "hinglish": 3}[lang]
    raw = phrases()["questions"][field]["chips"]
    if raw == "yesno":
        raw = phrases()["yesno"]
    return [{"value": c[0], "label": c[idx]} for c in raw]


def to_other(text: str, lang: str) -> str:
    """Rewrite second-person text into third person for 'checking for someone else' mode."""
    for pat, rep in phrases()["other_person"][L(lang)]:
        text = re.sub(pat, rep, text)
    return text


def profile_display(profile: dict[str, Any], lang: str) -> list[dict[str, str]]:
    out = []
    for f in phrases()["fields"]:
        v = profile.get(f)
        if v is None:
            continue
        out.append({"field": f, "label": field_label(f, lang), "value": value_label(f, v, lang)})
    return out


def scheme_text(scheme: dict[str, Any], key: str, lang: str) -> Any:
    """Pick the hi or en version of a bilingual scheme field (Hinglish users get English scheme text)."""
    val = scheme.get(key)
    if isinstance(val, dict) and "en" in val:
        return val["hi"] if L(lang) == "hi" else val["en"]
    return val


def opt(value: Optional[str]) -> str:
    return value or ""
