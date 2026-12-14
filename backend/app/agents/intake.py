"""Intake agent: free text -> structured profile fields (PRD 7.2 'intake').

The large LLM extracts raw values in JSON mode; code then does all unit maths
(lakh/hazar already numeric, monthly x12, bigha -> acres from units.json) and
validates with Pydantic. Fields the LLM leaves null are filled from the
deterministic pattern extractor, which only reads explicit statements.
"""
from __future__ import annotations

import json
import logging
from typing import Any, Optional

from app.agents import prompt_lib
from app.agents.extract_rules import extract, parse_for_field
from app.llm.client import LLMClient
from app.models.schemas import PROFILE_FIELDS, STATES, UserProfile

log = logging.getLogger(__name__)

LLM_KEYS = (
    "age", "gender", "state", "residence", "income_amount", "income_period", "category", "is_minority",
    "marital_status", "occupation", "land_amount", "land_unit", "is_income_tax_payer", "is_govt_employee",
    "has_bpl_card", "has_disability", "disability_percent", "education_level", "is_student",
    "is_pregnant_or_lactating", "num_children", "has_girl_child_under_10", "owns_pucca_house", "has_bank_account",
)


def land_to_acres(amount: float, unit: str, state: Optional[str], units: dict[str, Any]) -> tuple[Optional[float], bool]:
    """Convert a land amount to acres in code. Returns (acres, needs_confirmation)."""
    u = (unit or "acre").strip().lower()
    aliases = {"acres": "acre", "ekad": "acre", "एकड़": "acre", "hectares": "hectare", "ha": "hectare", "हेक्टेयर": "hectare",
               "bighas": "bigha", "bighe": "bigha", "बीघा": "bigha", "बीघे": "bigha", "dismil": "decimal", "बिस्वा": "biswa"}
    u = aliases.get(u, u)
    if u in units["fixed"]:
        return round(amount * units["fixed"][u]["acres"], 3), False
    table = units["bigha_by_state"]
    factor = table.get(state or "", table["_default"])["acres"]
    if u == "bigha":
        return round(amount * factor, 3), True
    if u == "biswa":
        return round(amount * factor / units["biswa_per_bigha"], 3), True
    return None, False


def from_llm_json(data: dict[str, Any], state_hint: Optional[str], units: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Map the LLM's raw keys to profile fields, doing unit conversion in code."""
    out: dict[str, Any] = {}
    notes: list[dict[str, str]] = []
    for k in PROFILE_FIELDS:
        if k in ("annual_income", "land_owned_acres"):
            continue
        v = data.get(k)
        if v is not None and v != "":
            out[k] = v
    if isinstance(out.get("state"), str):
        code = out["state"].strip().upper()
        if code not in STATES:
            # tolerate full names
            code = next((c for c, (en, hi, _) in STATES.items() if out["state"].strip().lower() in (en.lower(), hi)), None)
        if code:
            out["state"] = code
        else:
            out.pop("state")
    amt = data.get("income_amount")
    if isinstance(amt, (int, float)) and amt >= 0:
        period = str(data.get("income_period") or "year").lower()
        out["annual_income"] = int(round(amt * (12 if period.startswith("month") else 1)))
    land = data.get("land_amount")
    if isinstance(land, (int, float)) and land >= 0:
        state = out.get("state") or state_hint
        acres, confirm = land_to_acres(float(land), str(data.get("land_unit") or "acre"), state, units)
        if acres is not None:
            out["land_owned_acres"] = acres
            if confirm:
                notes.append({"type": "land", "raw": f"{land:g} {data.get('land_unit')}", "acres": f"{acres:g}", "state": state or "RJ"})
    return out, notes


def clean(fields: dict[str, Any]) -> dict[str, Any]:
    """Drop any value that fails validation instead of failing the whole profile."""
    good: dict[str, Any] = {}
    for k, v in fields.items():
        if k not in PROFILE_FIELDS:
            continue
        try:
            good[k] = getattr(UserProfile(**{k: v}), k)
        except Exception:  # noqa: BLE001 - pydantic validation of a single field
            log.info("Dropped invalid extracted value %s=%r", k, v)
    return good


async def run_intake(llm: LLMClient, text: str, profile: dict[str, Any], expected_field: Optional[str],
                     units: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, str]]]:
    """Return (new_fields, notes). new_fields contains only values found in this message."""
    rule_fields, rule_notes = extract(text, current=profile, expected_field=expected_field)

    def mock() -> str:
        return json.dumps({"__rules__": True})

    known = {k: v for k, v in profile.items() if v is not None}
    raw = await llm.complete(
        "intake",
        [{"role": "system", "content": prompt_lib.render("intake", current_profile=known, expected_field=expected_field or "none")},
         {"role": "user", "content": text}],
        mock=mock, json_mode=True, max_tokens=400, temperature=0.0,
    )
    llm_fields: dict[str, Any] = {}
    llm_notes: list[dict[str, str]] = []
    try:
        data = prompt_lib.parse_json(raw)
        if not data.get("__rules__"):
            llm_fields, llm_notes = from_llm_json({k: data.get(k) for k in LLM_KEYS}, profile.get("state"), units)
    except (ValueError, TypeError, json.JSONDecodeError):
        log.warning("Intake JSON could not be parsed; using rule extractor only")

    merged = dict(clean(llm_fields))
    for k, v in clean(rule_fields).items():
        merged.setdefault(k, v)
    # a direct answer to the question we asked wins (e.g. chip tap "rural")
    if expected_field:
        direct = clean(parse_for_field(expected_field, text, merged.get("state") or profile.get("state")))
        merged.update(direct)
    notes = llm_notes or rule_notes
    if "land_owned_acres" not in merged:
        notes = []
    return merged, notes
