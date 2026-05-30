from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Literal

Status = Literal["claimed", "already_owned", "skipped", "needs_manual", "failed", "dry_run", "checked"]


STATUS_ZH: dict[Status, str] = {
    "claimed": "已領取",
    "already_owned": "已擁有",
    "skipped": "已略過",
    "needs_manual": "需要手動處理",
    "failed": "失敗",
    "dry_run": "測試模式",
    "checked": "已檢查",
}


@dataclass(slots=True)
class Freebie:
    platform: str
    item_id: str
    title: str
    url: str
    kind: str = "game"
    source: str = ""
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return f"{self.platform}:{self.item_id}"


@dataclass(slots=True)
class ClaimResult:
    freebie: Freebie
    status: Status
    reason: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
