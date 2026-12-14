"""Independent labelling oracle for the eligibility evaluation.

These predicates were written by hand from each scheme's plain-language
description (DATA_TODO.md / the scheme 'description' text), WITHOUT reading or
calling the rule engine or the JSON rule trees. Comparing the engine against
this oracle is a differential test: any disagreement means either the JSON
rules or this reading of the scheme is wrong, and must be investigated.

Every profile passed in here is complete (no unknown fields).
"""
from __future__ import annotations

from typing import Any, Callable

P = dict[str, Any]
UNORGANISED = {"farmer", "daily_wage", "street_vendor", "artisan", "self_employed"}
STUDYING_AFTER_10 = {"secondary", "higher_secondary", "graduate", "postgraduate"}


def _rj(p: P) -> bool:
    return p["state"] == "RJ"


def _rj_senior(p: P) -> bool:
    """Women 55+, everyone else 58+ (Rajasthan pension age rules)."""
    return p["age"] >= (55 if p["gender"] == "female" else 58)


ORACLE: dict[str, Callable[[P], bool]] = {
    # agriculture
    "pm_kisan": lambda p: p["occupation"] == "farmer" and p["land_owned_acres"] > 0 and not p["is_income_tax_payer"] and not p["is_govt_employee"],
    "pmfby": lambda p: p["occupation"] == "farmer",
    "kcc": lambda p: p["occupation"] == "farmer" and p["age"] >= 18,
    "pm_kmy": lambda p: (p["occupation"] == "farmer" and 18 <= p["age"] <= 40 and 0 < p["land_owned_acres"] <= 4.94
                         and not p["is_income_tax_payer"] and not p["is_govt_employee"]),
    "soil_health_card": lambda p: p["occupation"] == "farmer",
    # health
    "pmjay": lambda p: p["age"] >= 70 or p["has_bpl_card"],
    # pensions
    "nsap_ignoaps": lambda p: p["age"] >= 60 and p["has_bpl_card"],
    "nsap_ignwps": lambda p: p["gender"] == "female" and p["marital_status"] == "widowed" and 40 <= p["age"] <= 79 and p["has_bpl_card"],
    "nsap_igndps": lambda p: p["has_disability"] and p["disability_percent"] >= 80 and 18 <= p["age"] <= 79 and p["has_bpl_card"],
    "apy": lambda p: 18 <= p["age"] <= 40 and not p["is_income_tax_payer"],
    "pm_sym": lambda p: (18 <= p["age"] <= 40 and p["annual_income"] <= 15000 * 12 and p["occupation"] in UNORGANISED
                         and not p["is_income_tax_payer"] and not p["is_govt_employee"]),
    # insurance
    "pmjjby": lambda p: 18 <= p["age"] <= 50,
    "pmsby": lambda p: 18 <= p["age"] <= 70,
    # housing
    "pmay_g": lambda p: (p["residence"] == "rural" and not p["owns_pucca_house"] and not p["is_income_tax_payer"]
                         and not p["is_govt_employee"] and p["annual_income"] <= 15000 * 12),
    "pmay_u": lambda p: p["residence"] == "urban" and not p["owns_pucca_house"] and p["annual_income"] <= 900000,
    "pm_surya_ghar": lambda p: p["owns_pucca_house"],
    # women & children
    "pmmvy": lambda p: p["gender"] == "female" and p["is_pregnant_or_lactating"] and not p["is_govt_employee"],
    "jsy": lambda p: p["gender"] == "female" and p["is_pregnant_or_lactating"] and (p["has_bpl_card"] or p["category"] in ("sc", "st")),
    "ssy": lambda p: p["has_girl_child_under_10"],
    "pmuy": lambda p: p["gender"] == "female" and p["age"] >= 18 and (p["has_bpl_card"] or p["category"] in ("sc", "st")),
    "pmgkay": lambda p: p["has_bpl_card"],
    # livelihood
    "vb_g_ram_g": lambda p: p["residence"] == "rural" and p["age"] >= 18,
    "day_nrlm": lambda p: p["gender"] == "female" and p["residence"] == "rural" and p["age"] >= 18,
    "ddu_gky": lambda p: (p["residence"] == "rural" and p["has_bpl_card"] and 15 <= p["age"] <= 45 and
                          (p["age"] <= 35 or p["gender"] == "female" or p["category"] in ("sc", "st") or p["has_disability"])),
    "pmkvy": lambda p: 15 <= p["age"] <= 45 and p["occupation"] in ("unemployed", "student", "daily_wage", "homemaker"),
    "pm_internship": lambda p: (21 <= p["age"] <= 24 and not p["is_student"] and p["occupation"] != "salaried" and p["annual_income"] <= 800000
                                and not p["is_govt_employee"] and p["education_level"] in ("secondary", "higher_secondary", "graduate")),
    "pm_svanidhi": lambda p: p["occupation"] == "street_vendor" and p["age"] >= 18,
    "pm_vishwakarma": lambda p: p["occupation"] == "artisan" and p["age"] >= 18 and not p["is_govt_employee"],
    "pm_mudra": lambda p: p["age"] >= 18 and p["occupation"] in ("self_employed", "street_vendor", "artisan", "unemployed"),
    "pmegp": lambda p: p["age"] >= 18 and p["occupation"] in ("unemployed", "self_employed", "artisan", "street_vendor", "homemaker", "student"),
    "stand_up_india": lambda p: p["age"] >= 18 and (p["category"] in ("sc", "st") or p["gender"] == "female"),
    "e_shram": lambda p: 16 <= p["age"] <= 59 and p["occupation"] in UNORGANISED and not p["is_income_tax_payer"] and not p["is_govt_employee"],
    "pmjdy": lambda p: p["age"] >= 10 and not p["has_bank_account"],
    # education
    "nsp_post_matric_sc": lambda p: p["category"] == "sc" and p["is_student"] and p["education_level"] in STUDYING_AFTER_10 and p["annual_income"] <= 250000,
    "nsp_pre_matric_sc": lambda p: p["category"] == "sc" and p["is_student"] and p["education_level"] == "primary" and p["annual_income"] <= 250000,
    "nsp_post_matric_st": lambda p: p["category"] == "st" and p["is_student"] and p["education_level"] in STUDYING_AFTER_10 and p["annual_income"] <= 250000,
    "nsp_pre_matric_st": lambda p: p["category"] == "st" and p["is_student"] and p["education_level"] == "primary" and p["annual_income"] <= 250000,
    "pm_yasasvi_post_matric": lambda p: p["category"] == "obc" and p["is_student"] and p["education_level"] in STUDYING_AFTER_10 and p["annual_income"] <= 250000,
    "pm_yasasvi_pre_matric": lambda p: p["category"] == "obc" and p["is_student"] and p["education_level"] == "primary" and p["annual_income"] <= 250000,
    "nsp_post_matric_minority": lambda p: p["is_minority"] and p["is_student"] and p["education_level"] in STUDYING_AFTER_10 and p["annual_income"] <= 200000,
    "nsp_pre_matric_minority": lambda p: p["is_minority"] and p["is_student"] and p["education_level"] == "primary" and p["annual_income"] <= 100000,
    "nsp_merit_cum_means_minority": lambda p: p["is_minority"] and p["is_student"] and p["education_level"] in ("higher_secondary", "graduate") and p["annual_income"] <= 250000,
    "nsp_disability_scholarship": lambda p: (p["has_disability"] and p["disability_percent"] >= 40 and p["is_student"]
                                             and p["education_level"] in STUDYING_AFTER_10 and p["annual_income"] <= 250000),
    "nmmss": lambda p: p["is_student"] and p["education_level"] == "primary" and p["annual_income"] <= 350000,
    "pm_vidyalaxmi": lambda p: p["is_student"] and p["education_level"] in ("higher_secondary", "graduate") and p["annual_income"] <= 800000,
    # Rajasthan
    "rj_maa_yojana": lambda p: _rj(p) and (p["has_bpl_card"] or (p["occupation"] == "farmer" and 0 < p["land_owned_acres"] <= 4.94)),
    "rj_vridhjan_pension": lambda p: _rj(p) and _rj_senior(p) and p["annual_income"] <= 48000,
    "rj_ekal_nari_pension": lambda p: (_rj(p) and p["gender"] == "female" and p["age"] >= 18 and p["marital_status"] in ("widowed", "divorced")
                                       and p["annual_income"] <= 60000),
    "rj_vishesh_yogyajan_pension": lambda p: _rj(p) and p["has_disability"] and p["disability_percent"] >= 40 and p["annual_income"] <= 60000,
    "rj_krishak_vridhjan_pension": lambda p: _rj(p) and p["occupation"] == "farmer" and 0 < p["land_owned_acres"] <= 4.94 and _rj_senior(p),
    "rj_kisan_samman_nidhi": lambda p: (_rj(p) and p["occupation"] == "farmer" and p["land_owned_acres"] > 0 and not p["is_income_tax_payer"]
                                        and not p["is_govt_employee"]),
    "rj_krishak_sathi": lambda p: _rj(p) and p["occupation"] in ("farmer", "daily_wage") and 5 <= p["age"] <= 70,
    "rj_lado_protsahan": lambda p: _rj(p) and p["has_girl_child_under_10"] and p["has_bpl_card"],
    "rj_kanyadan": lambda p: _rj(p) and p["gender"] == "female" and 18 <= p["age"] <= 40 and p["marital_status"] == "single" and p["has_bpl_card"],
    "rj_shahri_rozgar": lambda p: _rj(p) and p["residence"] == "urban" and 18 <= p["age"] <= 60,
    "rj_yuva_sambal": lambda p: (_rj(p) and p["education_level"] in ("graduate", "postgraduate") and 21 <= p["age"] <= 35
                                 and p["occupation"] == "unemployed" and p["annual_income"] < 200000),
    "rj_yuva_swarozgar": lambda p: _rj(p) and 18 <= p["age"] <= 45 and p["education_level"] != "none",
    "rj_vishesh_yogyajan_swarozgar": lambda p: _rj(p) and p["has_disability"] and p["disability_percent"] >= 40 and 18 <= p["age"] <= 55,
    "rj_anuprati_coaching": lambda p: (_rj(p) and (p["category"] in ("sc", "st", "obc", "ews") or p["is_minority"] or p["has_disability"])
                                       and p["annual_income"] < 800000 and p["education_level"] in STUDYING_AFTER_10),
    "rj_kalibai_scooty": lambda p: (_rj(p) and p["gender"] == "female" and p["is_student"] and p["education_level"] in ("higher_secondary", "graduate")
                                    and p["annual_income"] <= 250000),
}


def eligible_ids(profile: P, scheme_ids: list[str] | None = None) -> list[str]:
    """Scheme ids the oracle considers the profile eligible for (state schemes only for their own state)."""
    ids = scheme_ids or list(ORACLE)
    return sorted(i for i in ids if ORACLE[i](profile))
