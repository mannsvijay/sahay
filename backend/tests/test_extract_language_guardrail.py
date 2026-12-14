"""Pattern extractor, language detection, guardrail checks, text rendering."""
import pytest

from app.agents.extract_rules import extract, find_income, parse_for_field
from app.agents.guardrail import amounts, code_check
from app.agents.intake import land_to_acres
from app.agents.language import detect_language
from app.agents.scheme_lookup import mentioned_schemes, unknown_scheme_name
from app.services import text as T


@pytest.mark.parametrize("text,expected", [
    ("Main 45 saal ka kisan hoon, 2 acre zameen hai, UP se hoon",
     {"age": 45, "occupation": "farmer", "land_owned_acres": 2.0, "state": "UP", "gender": "male"}),
    ("मैं 62 साल की विधवा हूँ, गाँव में रहती हूँ, बीपीएल कार्ड है",
     {"age": 62, "marital_status": "widowed", "gender": "female", "residence": "rural", "has_bpl_card": True}),
    ("I am a 20 year old BSc student from Bihar, OBC, family income 1.8 lakh",
     {"age": 20, "occupation": "student", "is_student": True, "state": "BR", "category": "obc", "annual_income": 180000}),
    ("ghar ki kamai 8000 mahina hai, hum SC hain", {"annual_income": 96000, "category": "sc"}),
    ("I don't pay income tax and I am not a government employee", {"is_income_tax_payer": False, "is_govt_employee": False}),
])
def test_extract_examples(text, expected):
    got, _ = extract(text)
    for k, v in expected.items():
        assert got.get(k) == v, (k, got)


def test_extract_never_guesses():
    got, _ = extract("income bahut kam hai")
    assert "annual_income" not in got
    got, _ = extract("namaste")
    assert got == {}


def test_bigha_conversion_note():
    got, notes = extract("Mere paas 5 bigha zameen hai, Rajasthan")
    assert got["land_owned_acres"] == pytest.approx(3.2)
    got, _ = extract("Mere paas 5 bigha zameen hai, Uttar Pradesh")
    assert got["land_owned_acres"] == pytest.approx(3.1)
    assert notes and notes[0]["type"] == "land"


def test_land_to_acres(store):
    assert land_to_acres(1, "hectare", None, store.units)[0] == pytest.approx(2.471, abs=1e-3)
    acres, confirm = land_to_acres(2, "bigha", "WB", store.units)
    assert acres == pytest.approx(0.66) and confirm


def test_parse_for_field_answers():
    assert parse_for_field("has_bpl_card", "haan", None) == {"has_bpl_card": True}
    assert parse_for_field("is_income_tax_payer", "नहीं", None) == {"is_income_tax_payer": False}
    assert parse_for_field("residence", "rural", None) == {"residence": "rural"}
    assert parse_for_field("age", "45", None) == {"age": 45}
    assert parse_for_field("annual_income", "1.5 lakh", None) == {"annual_income": 150000}
    assert parse_for_field("state", "UP", None) == {"state": "UP"}


def test_income_monthly_and_hindi():
    assert find_income("मेरी मासिक आय 10 हज़ार है") == 120000
    assert find_income("saalana aamdani 2 lakh") == 200000


@pytest.mark.parametrize("text,lang", [
    ("मुझे पेंशन चाहिए", "hi"), ("Mujhe pension chahiye, main 65 saal ka hoon", "hinglish"),
    ("I am a farmer from Bihar", "en"), ("Kya mujhe Ayushman card milega?", "hinglish"),
])
def test_language(text, lang):
    assert detect_language(text)[0] == lang


def test_short_reply_keeps_previous_language():
    assert detect_language("UP", "hi")[0] == "hi"
    assert detect_language("45", "hinglish")[0] == "hinglish"


def test_scheme_mentions_and_unknown(store):
    assert "pm_kisan" in mentioned_schemes("PM Kisan ke documents", store.all())
    assert "pmjay" in mentioned_schemes("ayushman card kaise banega", store.all())
    assert unknown_scheme_name("PM Free Laptop Yojana kya hai?", store.all()) == "PM Free Laptop Yojana"
    assert unknown_scheme_name("Kya mujhe koi sarkari yojana milegi?", store.all()) is None


def test_amount_parsing():
    assert amounts("₹6,000 per year and ₹2 lakh cover") == {6000, 200000}
    assert amounts("Rs 436 premium") == {436}
    assert amounts("₹२,००० किस्त") == {2000}


def test_guardrail_code_check(store):
    src = "PM-KISAN ₹6,000 per year in three instalments of ₹2,000"
    ok, _ = code_check("You get ₹6,000 per year from PM-KISAN.", src, store.all())
    assert ok
    ok, problems = code_check("You get ₹10,000 per year.", src, store.all())
    assert not ok and "10000" in problems[0]
    ok, problems = code_check("You can also get the Super Kisan Bonus Yojana.", src, store.all())
    assert not ok


def test_text_helpers():
    assert T.fmt_inr(250000) == "₹2,50,000"
    assert T.fmt_inr(6000) == "₹6,000"
    assert T.fmt_inr(12345678) == "₹1,23,45,678"
    req = T.requirement({"field": "annual_income", "op": "lte", "value": 250000}, "en")
    assert req == "Annual family income must be at most ₹2,50,000"
    assert "BPL" in T.requirement({"field": "has_bpl_card", "op": "is_true"}, "en")
    assert T.to_other("You qualify because you are a farmer.", "en") == "They qualify because they are a farmer."
