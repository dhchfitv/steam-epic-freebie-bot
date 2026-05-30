from __future__ import annotations

import json
import subprocess
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Iterable
from urllib import request

from .models import ClaimResult, STATUS_ZH


def append_log(log_path: Path, line: str) -> None:
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as handle:
        handle.write(line.rstrip() + "\n")


def format_summary(results: Iterable[ClaimResult]) -> str:
    rows = list(results)
    if not rows:
        return "Steam/Epic 免費遊戲機器人：沒有找到新的 0 元遊戲或 DLC。"
    if not _interesting_results(rows):
        today = datetime.now(timezone(timedelta(hours=8))).strftime("%Y-%m-%d")
        return f"{today} 已檢查 Steam/Epic，沒有新品。"

    lines = ["Steam/Epic 免費遊戲機器人回報："]
    for result in rows:
        freebie = result.freebie
        status = STATUS_ZH.get(result.status, result.status)
        suffix = f" - {result.reason}" if result.reason else ""
        lines.append(f"[{status}] {freebie.platform} - {freebie.title}{suffix}")
        if freebie.url:
            lines.append(f"網址：{freebie.url}")
    return "\n".join(lines)


def _interesting_results(results: list[ClaimResult]) -> list[ClaimResult]:
    return [
        result
        for result in results
        if result.freebie.item_id != "platform-check"
        and result.status in {"claimed", "dry_run", "needs_manual", "failed"}
    ]


def _format_offer_end(value: str) -> str:
    if not value:
        return "未提供"
    try:
        end = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=8)))
        return end.strftime("%Y-%m-%d %H:%M 台灣時間")
    except Exception:
        return value


def _worth(result: ClaimResult) -> str:
    original = (result.freebie.metadata.get("original_price") or "").strip()
    if original and original != "0":
        return original
    if result.freebie.platform == "Epic":
        return "Epic 未提供"
    return "未提供"


def _embed_for(result: ClaimResult) -> dict:
    freebie = result.freebie
    status = STATUS_ZH.get(result.status, result.status)
    title = f"{freebie.title} ({freebie.platform}) 免費領取"
    fields = [
        {"name": "狀態", "value": status, "inline": True},
        {"name": "原價", "value": _worth(result), "inline": True},
    ]
    if result.reason:
        fields.append({"name": "備註", "value": result.reason[:1024], "inline": False})
    offer_end = _format_offer_end(freebie.metadata.get("offer_end", ""))
    if offer_end != "未提供":
        fields.append({"name": "限免至", "value": offer_end, "inline": True})
    embed = {
        "title": title[:256],
        "url": freebie.url or None,
        "color": 0x2F80ED if result.status in {"dry_run", "needs_manual", "checked"} else 0x2ECC71,
        "fields": fields,
    }
    image_url = freebie.metadata.get("image_url")
    if image_url:
        embed["image"] = {"url": image_url}
    return {key: value for key, value in embed.items() if value}


def _discord_payload(message: str, results: list[ClaimResult], mention: str) -> dict:
    interesting = _interesting_results(results)
    prefix = f"{mention.strip()} " if mention.strip() and interesting else ""
    if interesting:
        return {
            "content": (prefix + "Steam/Epic 免費遊戲機器人回報：")[:1900],
            "embeds": [_embed_for(result) for result in interesting[:10]],
            "allowed_mentions": {"parse": ["users", "roles"] if mention.strip() else []},
        }
    return {
        "content": (prefix + message)[:1900],
        "allowed_mentions": {"parse": ["users", "roles"] if mention.strip() else []},
    }


def notify_discord(webhook_url: str, message: str, results: list[ClaimResult], mention: str = "") -> bool:
    if not webhook_url:
        return False
    webhook_url = webhook_url.replace("discordapp.com", "discord.com")
    payload = json.dumps(_discord_payload(message, results, mention), ensure_ascii=False).encode("utf-8")
    req = request.Request(
        webhook_url,
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": "SteamEpicFreebieBot/0.1"},
        method="POST",
    )
    with request.urlopen(req, timeout=20) as response:
        return 200 <= response.status < 300


def notify_windows(message: str) -> None:
    short = message.replace("'", "''")[:500]
    script = (
        "[Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] | Out-Null;"
        "$template=[Windows.UI.Notifications.ToastTemplateType]::ToastText02;"
        "$xml=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent($template);"
        "$texts=$xml.GetElementsByTagName('text');"
        "$texts.Item(0).AppendChild($xml.CreateTextNode('Steam/Epic Freebie Bot')) | Out-Null;"
        f"$texts.Item(1).AppendChild($xml.CreateTextNode('{short}')) | Out-Null;"
        "$toast=[Windows.UI.Notifications.ToastNotification]::new($xml);"
        "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier('SteamEpicFreebieBot').Show($toast);"
    )
    try:
        subprocess.run(["powershell", "-NoProfile", "-Command", script], check=False, timeout=10)
    except Exception:
        pass


def send_report(webhook_url: str, log_path: Path, results: list[ClaimResult], mention: str = "") -> None:
    message = format_summary(results)
    append_log(log_path, message)
    try:
        if notify_discord(webhook_url, message, results, mention):
            return
    except Exception as exc:
        append_log(log_path, f"Discord notification failed: {exc}")
    notify_windows(message)
