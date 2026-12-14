"""Smart follow-up selection and merged checklist."""
from app.engine.checklist import build_checklist
from app.engine.followup import field_gain, field_scores, select_followup
from app.engine.matcher import match_all


def schemes():
    return [
        {"id": "a", "benefit_value_inr": 1, "eligibility": {"all": [{"field": "age", "op": "gte", "value": 18}, {"field": "has_bpl_card", "op": "is_true"}]}},
        {"id": "b", "benefit_value_inr": 1, "eligibility": {"all": [{"field": "age", "op": "gte", "value": 18}, {"field": "has_bpl_card", "op": "is_true"}, {"field": "gender", "op": "eq", "value": "female"}]}},
        {"id": "c", "benefit_value_inr": 1, "eligibility": {"all": [{"field": "residence", "op": "eq", "value": "rural"}]}},
        {"id": "d", "benefit_value_inr": 1, "eligibility": {"all": [{"field": "occupation", "op": "eq", "value": "farmer"}, {"field": "residence", "op": "eq", "value": "rural"}]}},
    ]


def test_scores_count_only_single_missing_field():
    prof = {"age": 30, "state": "UP", "annual_income": 1, "occupation": "farmer"}
    res = match_all(schemes(), prof)
    sc = field_scores(res)
    assert sc["has_bpl_card"] == (1, 2)   # only 'a' is unknown solely because of it
    assert sc["residence"] == (2, 2)      # 'c' and 'd'
    assert sc["gender"] == (0, 1)
    g = field_gain(res)
    assert g["residence"] == 2.0 and g["has_bpl_card"] == 1.0 + 0.5 and g["gender"] == 0.5


def test_highest_score_wins_and_critical_first():
    prof = {"age": 30, "state": "UP", "annual_income": 1, "occupation": "farmer"}
    res = match_all(schemes(), prof)
    assert select_followup(res, prof) == "residence"
    assert select_followup(res, prof, asked=["residence"]) == "has_bpl_card"
    prof2 = {"age": 30}
    assert select_followup(match_all(schemes(), prof2), prof2) == "state"  # critical first


def test_no_followup_when_nothing_to_gain():
    prof = {"age": 30, "state": "UP", "annual_income": 1, "occupation": "student", "residence": "urban", "has_bpl_card": False, "gender": "male"}
    assert select_followup(match_all(schemes(), prof), prof) is None


def test_failed_schemes_do_not_drive_questions():
    prof = {"age": 10, "state": "UP", "annual_income": 1, "occupation": "farmer", "residence": "urban"}
    sc = field_scores(match_all(schemes(), prof))
    assert "has_bpl_card" not in sc  # a and b already fail on age


def test_checklist_dedup_and_order(store):
    ids = ["pm_kisan", "pmjay", "nsap_ignoaps"]
    cl = build_checklist(ids, store.schemes, store.documents, "en")
    names = [c["id"] for c in cl]
    assert len(names) == len(set(names))
    assert names[0] == "aadhaar" and cl[0]["count"] == 3
    needed = {d for i in ids for d in store.get(i)["documents"]}
    assert set(names) == needed
    hi = build_checklist(ids, store.schemes, store.documents, "hi")
    assert hi[0]["name"] == "आधार कार्ड"


def test_checklist_empty_and_unknown_ids(store):
    assert build_checklist([], store.schemes, store.documents, "en") == []
    assert build_checklist(["nope"], store.schemes, store.documents, "en") == []
