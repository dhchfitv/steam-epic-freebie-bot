from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(slots=True)
class PlatformConfig:
    enabled: bool = True
    claim_enabled: bool = True
    max_items_per_run: int = 20


@dataclass(slots=True)
class AppConfig:
    root: Path
    discord_webhook_url: str
    discord_mention: str
    headless: bool
    dry_run: bool
    country: str
    locale: str
    timezone: str
    browser_executable_path: Path | None
    browser_profile_dir: Path
    state_path: Path
    log_path: Path
    steam: PlatformConfig
    epic: PlatformConfig


def _resolve(root: Path, value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else root / path


def load_config(path: Path | None = None) -> AppConfig:
    root = Path.cwd()
    config_path = path or root / "config.json"
    if not config_path.exists():
        fallback = root / "config.example.json"
        if not fallback.exists():
            raise FileNotFoundError("Missing config.json and config.example.json")
        config_path = fallback

    raw: dict[str, Any] = json.loads(config_path.read_text(encoding="utf-8-sig"))

    return AppConfig(
        root=root,
        discord_webhook_url=raw.get("discord_webhook_url", ""),
        discord_mention=raw.get("discord_mention", ""),
        headless=bool(raw.get("headless", False)),
        dry_run=bool(raw.get("dry_run", True)),
        country=raw.get("country", "TW"),
        locale=raw.get("locale", "zh-TW"),
        timezone=raw.get("timezone", "Asia/Taipei"),
        browser_executable_path=(
            _resolve(root, raw["browser_executable_path"])
            if raw.get("browser_executable_path")
            else None
        ),
        browser_profile_dir=_resolve(root, raw.get("browser_profile_dir", "data/browser-profile")),
        state_path=_resolve(root, raw.get("state_path", "data/claimed.json")),
        log_path=_resolve(root, raw.get("log_path", "data/freebie-bot.log")),
        steam=PlatformConfig(**raw.get("steam", {})),
        epic=PlatformConfig(**raw.get("epic", {})),
    )
