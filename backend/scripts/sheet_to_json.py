"""Convert the team's scheme spreadsheet (CSV export) into scheme JSON files (PRD 8.6).

Usage:
    python scripts/sheet_to_json.py data_sheet.csv            # writes app/data/schemes/{central,state}/<id>.json
    python scripts/sheet_to_json.py data_sheet.csv --dry-run  # validate only

Columns (see scripts/scheme_template.csv):
    id, name_en, name_hi, aliases, level, state, ministry, category, benefit_en, benefit_hi,
    benefit_value_inr, eligibility_json, documents, steps_en, steps_hi, description_en, description_hi,
    apply_url, source_url, last_verified, verified_by
List cells (aliases, category, documents, steps_*) are separated by " | ".
eligibility_json holds the rule tree as JSON, e.g. {"all": [{"field": "age", "op": "gte", "value": 60}]}.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys

from _common import DATA  # noqa: F401  (sets sys.path)
from app.models.schemas import Scheme

LIST_SEP = "|"


def split(cell: str) -> list[str]:
    return [x.strip() for x in (cell or "").split(LIST_SEP) if x.strip()]


def row_to_scheme(row: dict[str, str]) -> dict:
    val = (row.get("benefit_value_inr") or "").strip()
    desc_en, desc_hi = (row.get("description_en") or "").strip(), (row.get("description_hi") or "").strip()
    data = {
        "id": row["id"].strip(),
        "name": {"en": row["name_en"].strip(), "hi": row["name_hi"].strip()},
        "aliases": split(row.get("aliases", "")),
        "level": row["level"].strip(),
        "state": (row.get("state") or "").strip() or None,
        "ministry": row["ministry"].strip(),
        "category": split(row.get("category", "")),
        "benefit": {"en": row["benefit_en"].strip(), "hi": row["benefit_hi"].strip()},
        "benefit_value_inr": int(float(val)) if val else None,
        "eligibility": json.loads(row["eligibility_json"]),
        "documents": split(row.get("documents", "")),
        "steps": {"en": split(row.get("steps_en", "")), "hi": split(row.get("steps_hi", ""))},
        "apply_url": row["apply_url"].strip(),
        "source_url": row["source_url"].strip(),
        "last_verified": row["last_verified"].strip(),
        "verified_by": row["verified_by"].strip(),
    }
    if desc_en or desc_hi:
        data["description"] = {"en": desc_en, "hi": desc_hi}
    Scheme(**data)  # raises with a clear message if anything is wrong
    return data


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv_path")
    ap.add_argument("--out", default=str(DATA / "schemes"))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    from pathlib import Path
    out = Path(args.out)
    errors, written = 0, 0
    with open(args.csv_path, encoding="utf-8-sig", newline="") as f:
        for i, row in enumerate(csv.DictReader(f), start=2):
            try:
                data = row_to_scheme(row)
            except Exception as exc:  # noqa: BLE001 - report every bad row
                errors += 1
                print(f"Row {i} ({row.get('id', '?')}): {exc}", file=sys.stderr)
                continue
            if not args.dry_run:
                sub = out / ("central" if data["level"] == "central" else "state")
                sub.mkdir(parents=True, exist_ok=True)
                (sub / f"{data['id']}.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            written += 1
    print(f"{'Validated' if args.dry_run else 'Wrote'} {written} scheme(s); {errors} error(s).")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
