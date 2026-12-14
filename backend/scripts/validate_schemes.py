"""Validate all scheme JSON files (PRD 8.6): schema, field names, operators, document ids, URL and date formats.

Usage: python scripts/validate_schemes.py      (exit code 1 on any problem; used in CI)
"""
from __future__ import annotations

import json
import re
import sys
from datetime import date, timedelta

from _common import DATA
from app.engine.rules import validate_tree
from app.models.schemas import PROFILE_FIELDS, Scheme


def main() -> int:
    docs = json.loads((DATA / "documents.json").read_text(encoding="utf-8"))
    problems: list[str] = []
    ids: set[str] = set()
    files = sorted((DATA / "schemes").glob("*/*.json"))
    for path in files:
        rel = path.relative_to(DATA)
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            problems.append(f"{rel}: invalid JSON ({exc})")
            continue
        try:
            Scheme(**raw)
        except Exception as exc:  # noqa: BLE001
            problems.append(f"{rel}: schema error: {exc}")
            continue
        sid = raw["id"]
        if sid in ids:
            problems.append(f"{rel}: duplicate id {sid}")
        ids.add(sid)
        if path.stem != sid:
            problems.append(f"{rel}: file name must be {sid}.json")
        expected_dir = "central" if raw["level"] == "central" else "state"
        if path.parent.name != expected_dir:
            problems.append(f"{rel}: should be in schemes/{expected_dir}/")
        for e in validate_tree(raw["eligibility"], set(PROFILE_FIELDS)):
            problems.append(f"{rel}: rule error: {e}")
        for d in raw["documents"]:
            if d not in docs:
                problems.append(f"{rel}: unknown document id '{d}' (add it to documents.json)")
        for key in ("apply_url", "source_url"):
            if not re.match(r"^https://[a-z0-9.-]+\.[a-z]{2,}(/\S*)?$", raw[key], flags=re.IGNORECASE):
                problems.append(f"{rel}: {key} is not a valid https URL")
        try:
            d = date.fromisoformat(raw["last_verified"])
            if d > date.today() + timedelta(days=1):
                problems.append(f"{rel}: last_verified is in the future")
        except ValueError:
            problems.append(f"{rel}: last_verified must be YYYY-MM-DD")
        if len(raw["steps"]["en"]) != len(raw["steps"]["hi"]):
            problems.append(f"{rel}: steps.en and steps.hi have different lengths")
    for p in problems:
        print("ERROR", p)
    print(f"Checked {len(files)} scheme files: {len(problems)} problem(s).")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
