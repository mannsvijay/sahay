"""Builds eval/profiles.jsonl (100 synthetic test profiles) deterministically.

Each profile is complete (all 22 fields known), has an input sentence in Hindi,
English or Hinglish, and is labelled with ``expected_eligible`` by the
independent oracle in eval/oracle.py (not by the rule engine).

    python eval/build_eval_sets.py
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from oracle import ORACLE  # noqa: E402

STATES = ["RJ"] * 6 + ["UP", "BR", "MP", "DL"]
STATE_NAMES = {"UP": ("Uttar Pradesh", "उत्तर प्रदेश"), "BR": ("Bihar", "बिहार"), "MP": ("Madhya Pradesh", "मध्य प्रदेश"),
               "RJ": ("Rajasthan", "राजस्थान"), "DL": ("Delhi", "दिल्ली")}
OCC = {
    "farmer": ("farmer", "kisan", "किसान"), "student": ("student", "student", "छात्र"), "salaried": ("private job worker", "naukri karta", "नौकरीपेशा"),
    "self_employed": ("small shop owner", "dukaan chalata", "दुकानदार"), "daily_wage": ("daily wage labourer", "mazdoor", "मज़दूर"),
    "street_vendor": ("street vendor", "thela lagata", "ठेले वाला"), "artisan": ("carpenter", "badhai (karigar)", "बढ़ई"),
    "unemployed": ("unemployed", "berozgar", "बेरोज़गार"), "homemaker": ("homemaker", "grihini", "गृहिणी"), "retired": ("retired", "retired", "सेवानिवृत्त"),
}


def base(rng: random.Random) -> dict:
    return {
        "age": 30, "gender": "male", "state": rng.choice(STATES), "residence": rng.choice(["rural", "rural", "urban"]),
        "annual_income": 100000, "category": rng.choice(["general", "obc", "obc", "sc", "st", "ews"]), "is_minority": rng.random() < 0.15,
        "marital_status": "married", "occupation": "farmer", "land_owned_acres": 0.0, "is_income_tax_payer": False,
        "is_govt_employee": False, "has_bpl_card": rng.random() < 0.45, "has_disability": False, "disability_percent": 0,
        "education_level": rng.choice(["none", "primary", "secondary", "higher_secondary", "graduate"]), "is_student": False,
        "is_pregnant_or_lactating": False, "num_children": rng.choice([0, 1, 2, 3]), "has_girl_child_under_10": False,
        "owns_pucca_house": rng.random() < 0.5, "has_bank_account": rng.random() < 0.85,
    }


def archetype(kind: str, rng: random.Random) -> dict:
    p = base(rng)
    if kind == "farmer":
        p.update(occupation="farmer", age=rng.randint(22, 68), land_owned_acres=rng.choice([0.5, 1.0, 2.0, 3.5, 5.0, 8.0]),
                 annual_income=rng.choice([40000, 80000, 150000, 300000]), residence="rural", is_income_tax_payer=rng.random() < 0.1)
    elif kind == "widow":
        p.update(gender="female", marital_status="widowed", age=rng.randint(35, 82), occupation=rng.choice(["homemaker", "daily_wage", "unemployed"]),
                 annual_income=rng.choice([20000, 45000, 55000, 90000]), has_bpl_card=rng.random() < 0.7)
    elif kind == "student":
        lvl = rng.choice(["primary", "secondary", "higher_secondary", "graduate"])
        age = {"primary": rng.randint(13, 16), "secondary": rng.randint(16, 18), "higher_secondary": rng.randint(18, 22), "graduate": rng.randint(21, 25)}[lvl]
        p.update(occupation="student", is_student=True, education_level=lvl, age=age, marital_status="single", num_children=0,
                 annual_income=rng.choice([80000, 150000, 220000, 300000, 600000]), gender=rng.choice(["male", "female"]))
    elif kind == "vendor":
        p.update(occupation="street_vendor", age=rng.randint(20, 55), residence="urban", annual_income=rng.choice([90000, 150000, 200000]))
    elif kind == "artisan":
        p.update(occupation="artisan", age=rng.randint(19, 60), annual_income=rng.choice([60000, 120000, 180000]))
    elif kind == "elderly":
        p.update(age=rng.randint(60, 88), occupation=rng.choice(["retired", "unemployed", "farmer"]), annual_income=rng.choice([0, 30000, 50000, 200000]),
                 land_owned_acres=rng.choice([0.0, 1.0]), marital_status=rng.choice(["married", "widowed"]), gender=rng.choice(["male", "female"]))
    elif kind == "pregnant":
        p.update(gender="female", age=rng.randint(19, 36), is_pregnant_or_lactating=True, occupation=rng.choice(["homemaker", "daily_wage", "salaried"]),
                 annual_income=rng.choice([60000, 120000, 400000]), num_children=rng.choice([0, 1]))
    elif kind == "salaried":
        p.update(occupation="salaried", age=rng.randint(23, 58), annual_income=rng.choice([300000, 600000, 1200000]), residence="urban",
                 is_income_tax_payer=rng.random() < 0.6, is_govt_employee=rng.random() < 0.3, has_bpl_card=False, education_level="graduate")
    elif kind == "youth":
        p.update(occupation="unemployed", age=rng.randint(18, 26), marital_status="single", num_children=0,
                 education_level=rng.choice(["secondary", "higher_secondary", "graduate"]), annual_income=rng.choice([60000, 150000, 500000]))
    elif kind == "disabled":
        p.update(has_disability=True, disability_percent=rng.choice([40, 60, 80, 90]), age=rng.randint(12, 70),
                 occupation=rng.choice(["unemployed", "student", "artisan"]), annual_income=rng.choice([30000, 50000, 150000]))
        if p["occupation"] == "student":
            p.update(is_student=True, education_level=rng.choice(["primary", "secondary", "higher_secondary"]), age=rng.randint(14, 22), marital_status="single", num_children=0)
    elif kind == "mother":
        p.update(gender="female", age=rng.randint(24, 40), occupation=rng.choice(["homemaker", "self_employed", "daily_wage"]),
                 num_children=rng.choice([1, 2, 3]), has_girl_child_under_10=True, annual_income=rng.choice([70000, 150000, 350000]))
    elif kind == "daily_wage":
        p.update(occupation="daily_wage", age=rng.randint(18, 58), annual_income=rng.choice([60000, 100000, 170000, 200000]))
    if p["num_children"] == 0:
        p["has_girl_child_under_10"] = False
    if not p["has_disability"]:
        p["disability_percent"] = 0
    if p["occupation"] != "farmer" and kind not in ("elderly",):
        p["land_owned_acres"] = 0.0 if rng.random() < 0.8 else 1.0
    return p


def fmt_income(n: int, lang: str) -> str:
    if n >= 100000:
        v = f"{n / 100000:g}"
        return {"en": f"{v} lakh", "hinglish": f"{v} lakh", "hi": f"{v} लाख"}[lang]
    v = f"{n // 1000}"
    return {"en": f"{v} thousand", "hinglish": f"{v} hazar", "hi": f"{v} हज़ार"}[lang]


def sentence(p: dict, lang: str) -> str:
    st_en, st_hi = STATE_NAMES[p["state"]]
    occ_en, occ_hg, occ_hi = OCC[p["occupation"]]
    inc = fmt_income(p["annual_income"], lang) if p["annual_income"] else None
    fem = p["gender"] == "female"
    if lang == "en":
        parts = [f"I am a {p['age']} year old {'woman' if fem else 'man'}", f"{occ_en}", f"from {st_en}",
                 "living in a village" if p["residence"] == "rural" else "living in a town",
                 f"family income {inc} a year" if inc else "no income", f"{p['category'].upper()} category"]
        if p["marital_status"] == "widowed":
            parts.append("widow" if fem else "widower")
        if p["has_bpl_card"]:
            parts.append("I have a BPL card")
        if p["land_owned_acres"]:
            parts.append(f"{p['land_owned_acres']:g} acres of land")
        if p["has_disability"]:
            parts.append(f"{p['disability_percent']}% disability")
        if p["is_pregnant_or_lactating"]:
            parts.append("pregnant")
        return ", ".join(parts)
    if lang == "hinglish":
        parts = [f"Main {p['age']} saal {'ki' if fem else 'ka'} hoon", occ_hg, f"{st_en} se",
                 "gaon mein rehte hain" if p["residence"] == "rural" else "shahar mein rehte hain",
                 f"saal ki kamai {inc}" if inc else "koi kamai nahi", f"{p['category'].upper()} hain"]
        if p["marital_status"] == "widowed":
            parts.append("vidhwa" if fem else "vidhur")
        if p["has_bpl_card"]:
            parts.append("BPL card hai")
        if p["land_owned_acres"]:
            parts.append(f"{p['land_owned_acres']:g} acre zameen hai")
        if p["has_disability"]:
            parts.append(f"{p['disability_percent']}% viklang")
        if p["is_pregnant_or_lactating"]:
            parts.append("garbhvati hoon")
        return ", ".join(parts)
    parts = [f"मैं {p['age']} साल {'की' if fem else 'का'} हूँ", occ_hi, f"{st_hi} से",
             "गाँव में रहते हैं" if p["residence"] == "rural" else "शहर में रहते हैं",
             f"सालाना आय {inc}" if inc else "कोई कमाई नहीं", f"वर्ग {p['category'].upper()}"]
    if p["marital_status"] == "widowed":
        parts.append("विधवा" if fem else "विधुर")
    if p["has_bpl_card"]:
        parts.append("बीपीएल कार्ड है")
    if p["land_owned_acres"]:
        parts.append(f"{p['land_owned_acres']:g} एकड़ ज़मीन")
    if p["has_disability"]:
        parts.append(f"{p['disability_percent']}% दिव्यांग")
    if p["is_pregnant_or_lactating"]:
        parts.append("गर्भवती हूँ")
    return ", ".join(parts)


def main() -> None:
    rng = random.Random(2026)
    kinds = ["farmer", "widow", "student", "vendor", "artisan", "elderly", "pregnant", "salaried", "youth", "disabled", "mother", "daily_wage"]
    langs = ["hi", "en", "hinglish"]
    rows = []
    central = [i for i in ORACLE if not i.startswith("rj_")]
    for n in range(100):
        kind = kinds[n % len(kinds)]
        p = archetype(kind, rng)
        lang = langs[n % 3]
        ids = central + ([i for i in ORACLE if i.startswith("rj_")] if p["state"] == "RJ" else [])
        expected = sorted(i for i in ids if ORACLE[i](p))
        rows.append({"id": f"p{n + 1:03d}", "archetype": kind, "language": lang, "input": sentence(p, lang),
                     "expected_profile": p, "expected_eligible": expected})
    out = HERE / "profiles.jsonl"
    with out.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"Wrote {len(rows)} profiles to {out}")


if __name__ == "__main__":
    main()
