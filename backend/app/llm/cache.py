"""SQLite response cache keyed by sha256(model + prompt + input) (PRD 9.2).

Only the hash and the model's response are stored (never the raw prompt).
Entries expire after LLM_CACHE_TTL_HOURS.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any, Optional


class ResponseCache:
    def __init__(self, path: str, ttl_hours: int = 24, enabled: bool = True) -> None:
        self.enabled = enabled
        self.ttl = ttl_hours * 3600
        self._lock = threading.Lock()
        self._conn: Optional[sqlite3.Connection] = None
        if enabled:
            if path != ":memory:":
                Path(path).parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(path, check_same_thread=False)
            self._conn.execute("CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT NOT NULL, created REAL NOT NULL)")
            self._conn.commit()

    @staticmethod
    def make_key(model: str, messages: list[dict[str, Any]], json_mode: bool) -> str:
        blob = json.dumps({"m": model, "msgs": messages, "j": json_mode}, ensure_ascii=False, sort_keys=True)
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()

    def get(self, key: str) -> Optional[str]:
        if not self._conn:
            return None
        with self._lock:
            row = self._conn.execute("SELECT value, created FROM cache WHERE key = ?", (key,)).fetchone()
        if not row:
            return None
        value, created = row
        if time.time() - created > self.ttl:
            self.delete(key)
            return None
        return value

    def set(self, key: str, value: str) -> None:
        if not self._conn:
            return
        with self._lock:
            self._conn.execute("INSERT OR REPLACE INTO cache (key, value, created) VALUES (?, ?, ?)", (key, value, time.time()))
            self._conn.commit()

    def delete(self, key: str) -> None:
        if not self._conn:
            return
        with self._lock:
            self._conn.execute("DELETE FROM cache WHERE key = ?", (key,))
            self._conn.commit()

    def purge_expired(self) -> int:
        if not self._conn:
            return 0
        with self._lock:
            cur = self._conn.execute("DELETE FROM cache WHERE created < ?", (time.time() - self.ttl,))
            self._conn.commit()
            return cur.rowcount

    def count(self) -> int:
        if not self._conn:
            return 0
        with self._lock:
            return int(self._conn.execute("SELECT COUNT(*) FROM cache").fetchone()[0])
