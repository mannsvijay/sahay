import importlib.util
from pathlib import Path

_p = Path(__file__).resolve().parents[1] / "scripts" / "import_myscheme.py"
_spec = importlib.util.spec_from_file_location("import_myscheme", _p)
imp = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(imp)


def test_split_sections():
    text = "Some Scheme\nGovernment of Rajasthan\nDetails\nAbout it.\nBenefits\n₹5,000 per year\nEligibility\nAge 18+"
    head, sec = imp.split_sections(text)
    assert imp.detect_state(head) == "Rajasthan"
    assert sec["benefits"] == "₹5,000 per year" and sec["eligibility"] == "Age 18+"


def test_split_sections_skips_page_menu():
    # Real myScheme layout: a menu of section names first, then the header, then content.
    text = ("Back\nDetails\nBenefits\nEligibility\nSources And References\nFeedback\nCheck Eligibility\n"
            "Some Scheme\nLakshadweep\nSome Scheme\nCapitalSubsidy\nCheck Eligibility\n"
            "Details\nAbout it.\nBenefits\n₹5,000 per year\nEligibility\nAge 18+\n"
            "Sources And References\nhttps://example.gov.in")
    head, sec = imp.split_sections(text)
    assert imp.detect_state(head) == "Lakshadweep"
    assert sec["details"] == "About it."
    assert sec["references"] == "https://example.gov.in"


def test_central_scheme_stays_central():
    head = "Feedback\nCheck Eligibility\nAICTE Grant\nMinistry of Education\nAICTE Grant\nGrant"
    assert imp.detect_state(head) is None


def test_amounts():
    assert imp.amounts("Rs. 2 lakh and ₹1,500") == [1500, 200000]
    assert imp.amounts("for farmers 18 years and above") == []


def test_new_delhi_is_not_a_state():
    assert imp.detect_state("Ministry of X, New Delhi") is None


def test_duplicate_check():
    names = {imp.norm("PM-KISAN"), imp.norm("kisan samman nidhi")}
    assert imp.looks_like_tier1("Pradhan Mantri Kisan Samman Nidhi", names)
    assert not imp.looks_like_tier1("Mangla Pashu Bima Yojana", names)


def test_short_phrases_are_not_duplicates():
    names = {imp.norm("education loan"), imp.norm("agriculture")}
    assert not imp.looks_like_tier1("Assam Abhinandan Education Loan Subsidy Scheme", names)
    assert not imp.looks_like_tier1("Agriculture Academic Studies Scheme", names)


def test_footer_and_question_only_faq_are_dropped():
    text = ("Details\nAbout it.\nFrequently Asked Questions\nWhat is it?\n\nWho can apply?\n"
            "Sources And References\nGuidelines\nWas this helpful?\nNews and Updates\nShare")
    _, sec = imp.split_sections(text)
    assert "faq" not in sec
    assert sec["references"] == "Guidelines"


def test_official_links_skip_page_frame():
    pairs = [["Official Website", "https://lakshadweep.gov.in/industries"],
             ["digilocker", "https://www.digilocker.gov.in/"],
             ["Share", "https://www.facebook.com/sharer"],
             ["Guidelines", "https://www.myscheme.gov.in/schemes/x"]]
    assert imp.official_links(pairs) == [{"text": "Official Website", "url": "https://lakshadweep.gov.in/industries"}]


def test_english_text_on_hindi_page_is_not_kept_as_hindi():
    en = ("T", "Details\nAbout it.\nBenefits\nMoney\nEligibility\nAge 18+")
    hi_but_english = ("T", "विवरण\nAbout it.\nलाभ\nMoney\nपात्रता\nAge 18+")
    rec = imp.build_record("x", {"en": en, "hi": hi_but_english}, "test", None)
    assert "hi" not in rec["sections"] and "hi" not in rec["name"]
    real_hindi = ("योजना", "विवरण\nयह योजना किसानों के लिए है।\nलाभ\nहर साल सहायता\nपात्रता\nकिसान")
    rec2 = imp.build_record("x", {"en": en, "hi": real_hindi}, "test", None)
    assert rec2["name"]["hi"] == "योजना"
    assert rec2["sections"]["hi"]["benefits"] == "हर साल सहायता"


def test_suggest_filters_state_and_category(monkeypatch):
    from app import catalog
    fake = (
        {"id": "ms_a", "level": "state", "state": "Rajasthan", "categories": ["agriculture"], "name": {"en": "A"}},
        {"id": "ms_b", "level": "state", "state": "Bihar", "categories": ["agriculture"], "name": {"en": "B"}},
        {"id": "ms_c", "level": "central", "state": None, "categories": ["education"], "name": {"en": "C"}},
        {"id": "ms_d", "level": "central", "state": None, "categories": ["agriculture"], "name": {"en": "D"}},
    )
    monkeypatch.setattr(catalog, "load_catalog", lambda: fake)
    got = [s["id"] for s in catalog.suggest({"state": "Rajasthan", "occupation": "farmer"})]
    assert got == ["ms_a", "ms_d"]