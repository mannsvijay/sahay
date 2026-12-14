"""In-memory sessions with a 30-minute TTL (PRD 10). Nothing is written to disk."""
from __future__ import annotations

import secrets
import threading
import time
from typing import Any, Optional

PERSISTENT_KEYS = (
    "session_id", "messages", "language", "profile", "followups_asked", "asked_fields", "pending_field",
    "shown_scheme_ids", "simple_mode", "for_someone_else",
)


class SessionStore:
    def __init__(self, ttl_minutes: int = 30) -> None:
        self.ttl = ttl_minutes * 60
        self._data: dict[str, tuple[float, dict[str, Any]]] = {}
        self._lock = threading.Lock()

    def create(self) -> str:
        sid = secrets.token_urlsafe(12)
        with self._lock:
            self._data[sid] = (time.time(), {"session_id": sid, "profile": {}, "messages": [], "followups_asked": 0,
                                             "asked_fields": [], "pending_field": None, "shown_scheme_ids": []})
        return sid

    def get(self, sid: Optional[str]) -> Optional[dict[str, Any]]:
        if not sid:
            return None
        self.purge()
        with self._lock:
            item = self._data.get(sid)
            if not item:
                return None
            self._data[sid] = (time.time(), item[1])  # sliding expiry
            return dict(item[1])

    def save(self, sid: str, state: dict[str, Any]) -> None:
        keep = {k: state.get(k) for k in PERSISTENT_KEYS if k in state}
        keep["session_id"] = sid
        with self._lock:
            self._data[sid] = (time.time(), keep)

    def purge(self) -> int:
        now = time.time()
        with self._lock:
            dead = [k for k, (ts, _) in self._data.items() if now - ts > self.ttl]
            for k in dead:
                del self._data[k]
        return len(dead)

    def __len__(self) -> int:
        return len(self._data)
