from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

from playwright.sync_api import BrowserContext, TimeoutError as PlaywrightTimeoutError

from .config import AppConfig
from .models import ClaimResult, Freebie


STEAM_SEARCH_URL = (
    "https://store.steampowered.com/search/"
    "?specials=1&maxprice=free&category1=998%2C21&ndl=1"
)


def _id_from_url(url: str) -> str:
    path = urlparse(url).path.strip("/")
    match = re.search(r"(app|sub)/(\d+)", path)
    if match:
        return f"{match.group(1)}-{match.group(2)}"
    return path.replace("/", "-") or url


def discover(context: BrowserContext, config: AppConfig) -> list[Freebie]:
    page = context.new_page()
    page.goto(STEAM_SEARCH_URL, wait_until="domcontentloaded", timeout=60000)
    page.wait_for_timeout(2500)
    items = page.locator("a.search_result_row").evaluate_all(
        """
        rows => rows.map(row => {
          const title = row.querySelector('.title')?.textContent?.trim() || '';
          const href = row.href;
          const priceText = row.textContent || '';
          const discount = row.querySelector('.discount_pct')?.textContent?.trim() || '';
          const image = row.querySelector('img')?.src || '';
          const originalPrice = row.querySelector('.discount_original_price')?.textContent?.trim() || '';
          return { title, href, priceText, discount, image, originalPrice };
        })
        """
    )
    page.close()

    freebies: list[Freebie] = []
    for item in items:
        title = item.get("title", "")
        href = item.get("href", "")
        text = item.get("priceText", "").lower()
        discount = item.get("discount", "")
        if not title or not href:
            continue
        if "demo" in text or "free weekend" in text:
            continue
        is_zero_discount = "-100%" in discount or re.search(r"(free|nt\\$\\s*0|免費)", text, re.I)
        if not is_zero_discount:
            continue
        freebies.append(
            Freebie(
                platform="Steam",
                item_id=_id_from_url(href),
                title=title,
                url=href.split("?")[0],
                source=STEAM_SEARCH_URL,
                metadata={
                    "discount": discount,
                    "image_url": item.get("image", ""),
                    "original_price": item.get("originalPrice", ""),
                },
            )
        )
        if len(freebies) >= config.steam.max_items_per_run:
            break
    return freebies


def _blocked_reason(page_text: str) -> str | None:
    lowered = page_text.lower()
    checks = [
        ("captcha", "CAPTCHA detected"),
        ("sign in", "login required"),
        ("登入", "login required"),
        ("steam guard", "Steam Guard required"),
        ("agecheck", "age gate required"),
        ("年齡", "age gate required"),
    ]
    for token, reason in checks:
        if token in lowered:
            return reason
    return None


def claim(context: BrowserContext, freebie: Freebie, dry_run: bool) -> ClaimResult:
    page = context.new_page()
    try:
        page.goto(freebie.url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2500)
        text = page.locator("body").inner_text(timeout=10000)

        blocked = _blocked_reason(text)
        if blocked:
            return ClaimResult(freebie, "needs_manual", blocked)
        if re.search(r"(in library|在收藏庫中|已在您的收藏庫)", text, re.I):
            return ClaimResult(freebie, "already_owned", "已在收藏庫")
        if "free to play" in text.lower() and "-100%" not in text:
            return ClaimResult(freebie, "skipped", "一般免費遊玩項目，不是限時 0 元")

        button = page.get_by_text(re.compile(r"Add to Account|加入帳戶|Install Game|安裝遊戲", re.I)).first
        if button.count() == 0:
            return ClaimResult(freebie, "needs_manual", "找不到領取按鈕")
        if dry_run:
            return ClaimResult(freebie, "dry_run", "找到領取按鈕，測試模式未點擊")

        button.click(timeout=15000)
        page.wait_for_timeout(4000)
        text_after = page.locator("body").inner_text(timeout=10000)
        blocked = _blocked_reason(text_after)
        if blocked:
            return ClaimResult(freebie, "needs_manual", blocked)
        if re.search(r"(added to your account|in library|已加入|在收藏庫中|已在您的收藏庫)", text_after, re.I):
            return ClaimResult(freebie, "claimed", "領取完成")
        return ClaimResult(freebie, "needs_manual", "Steam 點擊後狀態不明")
    except PlaywrightTimeoutError as exc:
        return ClaimResult(freebie, "failed", f"逾時：{exc}")
    except Exception as exc:
        return ClaimResult(freebie, "failed", str(exc))
    finally:
        page.close()
