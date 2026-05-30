from __future__ import annotations

import argparse
import sys

from . import epic, steam
from .browser import browser_context
from .config import load_config
from .models import ClaimResult, Freebie
from .notify import send_report
from .state import ClaimState


def _platform_failure(platform: str, reason: str) -> ClaimResult:
    return ClaimResult(
        Freebie(platform=platform, item_id="platform-check", title=f"{platform} platform check", url=""),
        "failed",
        reason,
    )


def _platform_checked(platform: str, reason: str) -> ClaimResult:
    urls = {
        "Steam": "https://store.steampowered.com/search/?specials=1&maxprice=free&category1=998%2C21&ndl=1",
        "Epic": "https://store.epicgames.com/free-games",
    }
    return ClaimResult(
        Freebie(platform=platform, item_id="platform-check", title=f"{platform} 平台檢查", url=urls.get(platform, "")),
        "checked",
        reason,
    )


def run(dry_run_override: bool | None = None) -> int:
    config = load_config()
    state = ClaimState(config.state_path)
    dry_run = config.dry_run if dry_run_override is None else dry_run_override
    results: list[ClaimResult] = []

    with browser_context(config) as context:
        if config.steam.enabled:
            try:
                steam_items = steam.discover(context, config)
            except Exception as exc:
                results.append(_platform_failure("Steam", str(exc)))
                steam_items = []
            if not steam_items:
                results.append(_platform_checked("Steam", "沒有找到符合條件的 0 元項目"))
            steam_result_count = len(results)
            for item in steam_items:
                if state.has_terminal_record(item):
                    continue
                result = steam.claim(context, item, dry_run or not config.steam.claim_enabled)
                state.record(result)
                results.append(result)
            if steam_items and len(results) == steam_result_count:
                results.append(_platform_checked("Steam", "沒有新的未處理 0 元項目，已擁有項目不重複通知"))

        if config.epic.enabled:
            try:
                epic_items = epic.discover(context, config)
            except Exception as exc:
                results.append(_platform_failure("Epic", str(exc)))
                epic_items = []
            if not epic_items:
                results.append(_platform_checked("Epic", "沒有找到符合條件的 0 元項目"))
            epic_result_count = len(results)
            for item in epic_items:
                if state.has_record(item):
                    continue
                if not config.epic.claim_enabled:
                    result = ClaimResult(item, "needs_manual", "Epic 自動領取已關閉，請用網址手動領取")
                else:
                    result = epic.claim(context, item, dry_run)
                state.record(result)
                results.append(result)
            if epic_items and len(results) == epic_result_count:
                results.append(_platform_checked("Epic", "沒有新的未處理 0 元項目"))

    send_report(config.discord_webhook_url, config.log_path, results, config.discord_mention)
    return 0


def open_epic_freebies() -> int:
    config = load_config()
    results: list[ClaimResult] = []
    with browser_context(config) as context:
        try:
            items = epic.discover(context, config)
        except Exception as exc:
            results.append(_platform_failure("Epic", str(exc)))
            send_report(config.discord_webhook_url, config.log_path, results, config.discord_mention)
            return 1

        if not items:
            results.append(_platform_checked("Epic", "沒有找到符合條件的 0 元項目"))
            send_report(config.discord_webhook_url, config.log_path, results, config.discord_mention)
            return 0

        results.extend(epic.open_for_manual_claim(context, items))
        send_report(config.discord_webhook_url, config.log_path, results, config.discord_mention)
        print("Epic freebie pages are open. Claim manually, then close the browser window to finish.")
        try:
            while context.pages:
                context.pages[0].wait_for_timeout(1000)
        except Exception:
            pass
    return 0


def login(platform: str) -> int:
    config = load_config()
    with browser_context(config) as context:
        if platform in {"steam", "both"}:
            steam_page = context.new_page()
            steam_page.goto("https://store.steampowered.com/login/", wait_until="domcontentloaded")
        if platform in {"epic", "both"}:
            epic_page = context.new_page()
            epic_page.goto("https://store.epicgames.com/login", wait_until="domcontentloaded")
        print(f"Login browser is open for {platform}. Log in, then close the browser window to finish.")
        try:
            while context.pages:
                context.pages[0].wait_for_timeout(1000)
        except Exception:
            pass
    return 0


def notify_test() -> int:
    config = load_config()
    send_report(config.discord_webhook_url, config.log_path, [], config.discord_mention)
    print("Notification test sent or logged.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="freebie_bot")
    sub = parser.add_subparsers(dest="command", required=True)
    run_parser = sub.add_parser("run")
    run_parser.add_argument("--dry-run", action="store_true", help="detect only; do not click claim buttons")
    run_parser.add_argument("--claim", action="store_true", help="force real claiming, overriding config dry_run")
    login_parser = sub.add_parser("login")
    login_parser.add_argument("--platform", choices=["steam", "epic", "both"], default="both")
    sub.add_parser("open-epic", help="open current Epic freebies for manual claiming")
    sub.add_parser("notify-test")
    args = parser.parse_args(argv)

    if args.command == "run":
        override = True if args.dry_run else False if args.claim else None
        return run(override)
    if args.command == "login":
        return login(args.platform)
    if args.command == "open-epic":
        return open_epic_freebies()
    if args.command == "notify-test":
        return notify_test()
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
