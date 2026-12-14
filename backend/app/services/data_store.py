"""Loads and serves scheme, document and unit data from JSON files.

Schemes live in ``data/schemes/{central,state}/*.json`` so they can be edited
without code changes (PRD 15, Maintainability).
"""
from __future__ import annotations

import json
import logging
import threading
from datetime import date
from pathlib import Path
from typing import Any, Optional

from app.config import get_settings
from app.models.schemas import Scheme

log = logging.getLogger(__name__)


class DataStore:
    """In-memory, thread-safe view of the scheme database."""

    def __init__(self, data_dir: Optional[str] = None) -> None:
        self.data_dir = Path(data_dir or get_settings().data_dir)
        self._lock = threading.RLock()
        self.schemes: dict[str, dict[str, Any]] = {}
        self.documents: dict[str, dict[str, str]] = {}
        self.units: dict[str, Any] = {}
        self.version = 0
        self.reload()

    # ------------------------------------------------------------------ loading
    def reload(self) -> None:
        with self._lock:
            schemes: dict[str, dict[str, Any]] = {}
            for path in sorted((self.data_dir / "schemes").glob("*/*.json")):
                raw = json.loads(path.read_text(encoding="utf-8"))
                scheme = Scheme(**raw)  # validates; raises on bad data
                if scheme.id in schemes:
                    raise ValueError(f"duplicate scheme id {scheme.id} in {path}")
                schemes[scheme.id] = raw
            self.schemes = schemes
            self.documents = json.loads((self.data_dir / "documents.json").read_text(encoding="utf-8"))
            self.units = json.loads((self.data_dir / "units.json").read_text(encoding="utf-8"))
            missing = {d for s in schemes.values() for d in s["documents"]} - set(self.documents)
            if missing:
                raise ValueError(f"documents.json is missing ids: {sorted(missing)}")
            self.version += 1
            log.info("Loaded %d schemes (version %d)", len(schemes), self.version)

    # ------------------------------------------------------------------ queries
    def all(self) -> list[dict[str, Any]]:
        return list(self.schemes.values())

    def get(self, scheme_id: str) -> Optional[dict[str, Any]]:
        return self.schemes.get(scheme_id)

    def applicable(self, state: Optional[str]) -> list[dict[str, Any]]:
        """Central schemes plus state schemes for the given state (all state schemes if unknown)."""
        out = []
        for s in self.schemes.values():
            if s["level"] == "central" or state is None or s["state"] == state:
                out.append(s)
        return out

    def filter(self, level: Optional[str] = None, state: Optional[str] = None, category: Optional[str] = None) -> list[dict[str, Any]]:
        out = []
        for s in self.schemes.values():
            if level and s["level"] != level:
                continue
            if state and s["level"] == "state" and s["state"] != state.upper():
                continue
            if state and level == "state" and s["state"] != state.upper():
                continue
            if category and category not in s["category"]:
                continue
            out.append(s)
        return out

    def doc_name(self, doc_id: str, lang: str) -> str:
        d = self.documents.get(doc_id, {})
        return d.get("hi" if lang == "hi" else "en", doc_id)

    def doc_tip(self, doc_id: str, lang: str) -> str:
        d = self.documents.get(doc_id, {})
        return d.get("tip_hi" if lang == "hi" else "tip_en", "")

    def scheme_name(self, scheme: dict[str, Any], lang: str) -> str:
        return scheme["name"]["hi" if lang == "hi" else "en"]

    # ------------------------------------------------------------------ admin writes
    def save(self, payload: dict[str, Any]) -> dict[str, Any]:
        """Validate and write a scheme JSON file, then reload. Returns the stored scheme."""
        scheme = Scheme(**payload)
        sub = "central" if scheme.level == "central" else "state"
        path = self.data_dir / "schemes" / sub / f"{scheme.id}.json"
        with self._lock:
            # remove an older copy in the other folder if the level changed
            for other in (self.data_dir / "schemes").glob(f"*/{scheme.id}.json"):
                if other != path:
                    other.unlink()
            path.parent.mkdir(parents=True, exist_ok=True)
            data = scheme.model_dump(exclude_none=True)
            data.setdefault("state", None)
            data.setdefault("benefit_value_inr", None)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            self.reload()
        return self.schemes[scheme.id]

    def mark_verified(self, scheme_id: str, verified_by: str) -> dict[str, Any]:
        s = self.get(scheme_id)
        if s is None:
            raise KeyError(scheme_id)
        payload = dict(s)
        payload["last_verified"] = date.today().isoformat()
        payload["verified_by"] = verified_by
        return self.save(payload)


_store: Optional[DataStore] = None


def get_store() -> DataStore:
    global _store
    if _store is None:
        _store = DataStore()
    return _store


def set_store(store: DataStore) -> None:
    global _store
    _store = store
