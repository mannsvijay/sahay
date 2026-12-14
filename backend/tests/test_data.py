"""Scheme data integrity (mirrors scripts/validate_schemes.py)."""
import json
import re
from pathlib import Path

from app.engine.rules import validate_tree
from app.models.schemas import PROFILE_FIELDS, Scheme

DATA = Path(__file__).resolve().parent.parent / "app" / "data"


def test_scheme_counts(store):
    central = [s for s in store.all() if s["level"] == "central"]
    state = [s for s in store.all() if s["level"] == "state"]
    assert len(central) >= 45
    assert len(state) >= 15 and all(s["state"] == "RJ" for s in state)


def test_every_file_validates():
    for path in (DATA / "schemes").glob("*/*.json"):
        raw = json.loads(path.read_text(encoding="utf-8"))
        Scheme(**raw)
        assert path.stem == raw["id"]
        assert path.parent.name == ("central" if raw["level"] == "central" else "state")
        assert validate_tree(raw["eligibility"], set(PROFILE_FIELDS)) == []


def test_links_dates_and_bilingual(store):
    for s in store.all():
        assert s["apply_url"].startswith("https://") and s["source_url"].startswith("https://")
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", s["last_verified"])
        assert s["name"]["hi"] and s["benefit"]["hi"] and len(s["steps"]["hi"]) == len(s["steps"]["en"]) >= 2
        assert re.search(r"[ऀ-ॿ]", s["name"]["hi"]), s["id"]


def test_documents_master_list(store):
    for s in store.all():
        for d in s["documents"]:
            assert d in store.documents
            assert store.documents[d]["en"] and store.documents[d]["hi"]


def test_units_file(store):
    assert store.units["fixed"]["hectare"]["acres"] > 2.47
    assert "RJ" in store.units["bigha_by_state"] and "UP" in store.units["bigha_by_state"]
    for k, v in store.units["bigha_by_state"].items():
        assert v["source"]


def test_sheet_roundtrip(tmp_path):
    import subprocess
    import sys
    scripts = Path(__file__).resolve().parent.parent / "scripts"
    csv_path = tmp_path / "export.csv"
    out_dir = tmp_path / "schemes"
    r = subprocess.run([sys.executable, str(scripts / "json_to_sheet.py"), str(csv_path)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    r = subprocess.run([sys.executable, str(scripts / "sheet_to_json.py"), str(csv_path), "--out", str(out_dir)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr + r.stdout
    original = json.loads((DATA / "schemes" / "central" / "pm_kisan.json").read_text(encoding="utf-8"))
    again = json.loads((out_dir / "central" / "pm_kisan.json").read_text(encoding="utf-8"))
    assert again["eligibility"] == original["eligibility"] and again["steps"] == original["steps"]
    r = subprocess.run([sys.executable, str(scripts / "sheet_to_json.py"), str(scripts / "scheme_template.csv"), "--dry-run"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_validate_script_passes():
    import subprocess
    import sys
    scripts = Path(__file__).resolve().parent.parent / "scripts"
    r = subprocess.run([sys.executable, str(scripts / "validate_schemes.py")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
