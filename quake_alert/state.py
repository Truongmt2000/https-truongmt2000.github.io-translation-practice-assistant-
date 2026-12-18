"""Persistent seen-event IDs for alert deduplication."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class SeenEventStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def exists(self) -> bool:
        return self.path.is_file()

    def load(self) -> set[str]:
        if not self.exists():
            return set()
        raw = json.loads(self.path.read_text(encoding="utf-8"))
        ids = raw.get("event_ids") if isinstance(raw, dict) else raw
        if not isinstance(ids, list):
            return set()
        return {str(item) for item in ids}

    def save(self, event_ids: set[str], *, meta: dict[str, Any] | None = None) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload: dict[str, Any] = {
            "event_ids": sorted(event_ids),
        }
        if meta:
            payload["meta"] = meta
        self.path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
