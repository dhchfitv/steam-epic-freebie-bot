from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .models import ClaimResult, Freebie


class ClaimState:
    def __init__(self, path: Path):
        self.path = path
        self.data: dict[str, Any] = {"items": {}}
        self.load()

    def load(self) -> None:
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding="utf-8"))
        self.data.setdefault("items", {})

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")

    def has_terminal_record(self, item: Freebie) -> bool:
        record = self.data["items"].get(item.key)
        return bool(record and record.get("status") in {"claimed", "already_owned", "skipped"})

    def has_record(self, item: Freebie) -> bool:
        return item.key in self.data["items"]

    def get_record(self, item: Freebie) -> dict[str, Any] | None:
        record = self.data["items"].get(item.key)
        return record if isinstance(record, dict) else None

    def record(self, result: ClaimResult) -> None:
        self.data["items"][result.freebie.key] = {
            "platform": result.freebie.platform,
            "item_id": result.freebie.item_id,
            "title": result.freebie.title,
            "url": result.freebie.url,
            "kind": result.freebie.kind,
            "status": result.status,
            "reason": result.reason,
            "timestamp": result.timestamp,
        }
        self.save()
