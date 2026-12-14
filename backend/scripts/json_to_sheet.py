"""Export all scheme JSON files to one CSV, in the same format sheet_to_json.py reads.

Usage: python scripts/json_to_sheet.py schemes_export.csv
Useful for moving the current data into Google Sheets for team verification.
"""
from __future__ import annotations

import csv
import json
import sys

from _common import DATA

COLUMNS = ["id", "name_en", "name_hi", "aliases", "level", "state", "ministry", "category", "benefit_en", "benefit_hi",
           "benefit_value_inr", "eligibility_json", "documents", "steps_en", "steps_hi", "description_en", "description_hi",
           "apply_url", "source_url", "last_verified", "verified_by"]


def main(path: str) -> int:
    rows = []
    for p in sorted((DATA / "schemes").glob("*/*.json")):
        s = json.loads(p.read_text(encoding="utf-8"))
        d = s.get("description") or {}
        rows.append({
            "id": s["id"], "name_en": s["name"]["en"], "name_hi": s["name"]["hi"], "aliases": " | ".join(s.get("aliases", [])),
            "level": s["level"], "state": s.get("state") or "", "ministry": s["ministry"], "category": " | ".join(s["category"]),
            "benefit_en": s["benefit"]["en"], "benefit_hi": s["benefit"]["hi"], "benefit_value_inr": s.get("benefit_value_inr") or "",
            "eligibility_json": json.dumps(s["eligibility"], ensure_ascii=False), "documents": " | ".join(s["documents"]),
            "steps_en": " | ".join(s["steps"]["en"]), "steps_hi": " | ".join(s["steps"]["hi"]),
            "description_en": d.get("en", ""), "description_hi": d.get("hi", ""), "apply_url": s["apply_url"],
            "source_url": s["source_url"], "last_verified": s["last_verified"], "verified_by": s["verified_by"],
        })
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"Exported {len(rows)} schemes to {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else "schemes_export.csv"))
