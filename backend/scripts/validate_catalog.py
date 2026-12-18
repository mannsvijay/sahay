#!/usr/bin/env python3
"""Check tier-2 catalog files. Run: python scripts/validate_catalog.py"""
import json
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "app" / "data"
REQUIRED = {"id", "tier", "name", "level", "sections", "source_url"}


def main() -> int:
    tier1_ids = {json.loads(p.read_text(encoding="utf-8")).get("id")
                 for p in (DATA / "schemes").rglob("*.json")}
    files = sorted((DATA / "catalog").glob("*.json"))
    errors, seen = [], set()
    for p in files:
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            errors.append(f"{p.name}: bad JSON ({e})")
            continue
        if missing := REQUIRED - d.keys():
            errors.append(f"{p.name}: missing {sorted(missing)}")
            continue
        if d["tier"] != "catalog":
            errors.append(f"{p.name}: tier must be 'catalog'")
        if d["level"] not in {"central", "state"}:
            errors.append(f"{p.name}: level must be central or state")
        if d["level"] == "state" and not d.get("state"):
            errors.append(f"{p.name}: state scheme without a state")
        if d["id"] in tier1_ids:
            errors.append(f"{p.name}: id clashes with a tier-1 scheme")
        if d["id"] in seen:
            errors.append(f"{p.name}: duplicate id")
        seen.add(d["id"])
        if not d["sections"].get("en"):
            errors.append(f"{p.name}: no English text")
    for e in errors:
        print("ERROR", e)
    print(f"{len(files)} catalog files checked, {len(errors)} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())