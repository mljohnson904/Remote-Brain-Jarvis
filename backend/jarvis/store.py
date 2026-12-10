"""A small private JSON store for live operational records: handoffs, activity and proposal reviews.

These are not owner-approved memory, so they stay out of Git (PROTOCOL.md: only the owner's words make a
fact). One file per collection, written atomically under a process-wide lock.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import threading
import uuid
from pathlib import Path

_lock = threading.RLock()
ACTIVITY_LIMIT = 500


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def new_id() -> str:
    return uuid.uuid4().hex[:16]


class Store:
    def __init__(self, root: Path):
        self.root = root

    def lock(self):
        return _lock

    def load(self, name: str) -> list[dict]:
        p = self.root / f"{name}.json"
        if not p.is_file():
            return []
        return json.loads(p.read_text())

    def save(self, name: str, items: list[dict]) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        p = self.root / f"{name}.json"
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(items, indent=1))
        os.replace(tmp, p)

    def log(self, actor: str, description: str, kind: str, target_id: str) -> None:
        items = self.load("activity")
        items.insert(0, {"id": new_id(), "actor": actor, "description": description, "createdAt": now(),
                         "target": {"kind": kind, "id": target_id}})
        self.save("activity", items[:ACTIVITY_LIMIT])
