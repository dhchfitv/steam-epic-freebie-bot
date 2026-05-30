from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urljoin

from playwright.sync_api import BrowserContext, TimeoutError as PlaywrightTimeoutError

from .config import AppConfig
from .models import ClaimResult, Freebie


EPIC_PROMO_API = "https://store-site-backend-static.ak.epicgames.com/freeGamesPromotions"
EPIC_BASE = "https://store.epicgames.com"
EPIC_FREE_GAMES_URL = "https://store.epicgames.com/free-games"


def _now_between(start: str | None, end: str | None) -> bool:
    now = datetime.now(timezone.utc)
    if start:
        start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
        if now < start_dt:
            return False
    if end:
        end_dt = datetime.fromisoformat(end.replace("Z", "+00:00"))
        if now > end_dt:
            return False
    return True


def _url_from_item(item: dict) -> str | None:
    mappings = item.get("catalogNs", {}).get("mappings") or []
    for mapping in mappings:
        page_slug = mapping.get("pageSlug")
        if page_slug:
            return urljoin(EPIC_BASE, f"/p/{page_slug}")
    product_slug = item.get("productSlug")
    if product_slug:
        return urljoin(EPIC_BASE, f"/p/{product_slug}")
    return None


def _category_paths(item: dict) -> set[str]:
    return {category.get("path", "") for category in item.get("categories") or []}


def _image_url(item: dict) -> str:
    images = item.get("keyImages") or []
    preferred = ["OfferImageWide", "DieselStoreFrontWide", "VaultClosed", "OfferImageTall"]
    for image_type in preferred:
        for image in images:
            if image.get("type") == image_type and image.get("url"):
                return image["url"]
    for image in images:
        if image.get("url"):
            return image["url"]
    return ""


def discover(context: BrowserContext, config: AppConfig) -> list[Freebie]:
    url = f"{EPIC_PROMO_API}?locale={config.locale}&country={config.country}&allowCountries={config.country}"
    response = context.request.get(url, timeout=60000)
    if not response.ok:
        raise RuntimeError(f"Epic promotions API failed: HTTP {response.status} {response.status_text}")
    data = response.json()
    elements = data.get("data", {}).get("Catalog", {}).get("searchStore", {}).get("elements", [])

    freebies: list[Freebie] = []
    for item in elements:
        title = item.get("title", "")
        item_id = item.get("id") or item.get("namespace") or title
        price = item.get("price", {}).get("totalPrice", {})
        original = price.get("originalPrice")
        discount = price.get("discountPrice")
        promotions = item.get("promotions") or {}
        promotional_offers = promotions.get("promotionalOffers") or []
        upcoming_offers = promotions.get("upcomingPromotionalOffers") or []
        active_offer = None
        for bucket in promotional_offers:
            for offer in bucket.get("promotionalOffers", []):
                if offer.get("discountSetting", {}).get("discountPercentage") == 0 and _now_between(
                    offer.get("startDate"), offer.get("endDate")
                ):
                    active_offer = offer
                    break
            if active_offer:
                break
        if not active_offer:
            continue
        categories = _category_paths(item)
        is_epic_free_promo = "freegames" in categories or "freegames/vaulted" in categories
        if original in (None, 0) and discount == 0 and not is_epic_free_promo:
            continue
        page_url = _url_from_item(item)
        if not page_url:
            continue
        kind = "dlc" if "addons" in categories else "game"
        freebies.append(
            Freebie(
                platform="Epic",
                item_id=str(item_id),
                title=title,
                url=page_url,
                kind=kind,
                source=url,
                metadata={
                    "offer_end": active_offer.get("endDate"),
                    "has_upcoming_offer": bool(upcoming_offers),
                    "image_url": _image_url(item),
                    "original_price": price.get("fmtPrice", {}).get("originalPrice") or "",
                    "currency": price.get("currencyCode") or "",
                },
            )
        )
        if len(freebies) >= config.epic.max_items_per_run:
            break
    return freebies


def _blocked_reason(text: str) -> str | None:
    lowered = text.lower()
    checks = [
        ("captcha", "CAPTCHA detected"),
        ("two-factor", "2FA required"),
        ("two factor", "2FA required"),
        ("security code", "2FA required"),
        ("sign in", "login required"),
        ("登入", "login required"),
        ("payment", "payment/checkout uncertainty"),
        ("付款", "payment/checkout uncertainty"),
    ]
    for token, reason in checks:
        if token in lowered:
            return reason
    return None


def claim(context: BrowserContext, freebie: Freebie, dry_run: bool) -> ClaimResult:
    page = context.new_page()
    try:
        page.goto(freebie.url, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(5000)
        text = page.locator("body").inner_text(timeout=15000)
        blocked = _blocked_reason(text)
        if blocked:
            return ClaimResult(freebie, "needs_manual", blocked)
        if any(token in text.lower() for token in ["in library", "owned", "已在收藏庫", "已擁有"]):
            return ClaimResult(freebie, "already_owned", "已擁有")

        claim_button = page.get_by_role("button", name=re.compile(r"Get|取得|獲取|Buy Now|立即購買", re.I)).first
        if claim_button.count() == 0:
            claim_button = page.get_by_text(re.compile(r"Get|取得|獲取", re.I)).first
        if claim_button.count() == 0:
            return ClaimResult(freebie, "needs_manual", "找不到領取按鈕")
        if dry_run:
            return ClaimResult(freebie, "dry_run", "找到領取按鈕，測試模式未點擊")

        claim_button.click(timeout=20000)
        page.wait_for_timeout(6000)

        text_after = page.locator("body").inner_text(timeout=15000)
        blocked = _blocked_reason(text_after)
        if blocked:
            return ClaimResult(freebie, "needs_manual", blocked)

        place_order = page.get_by_role("button", name=re.compile(r"Place Order|下訂單|訂購|確認訂單", re.I)).first
        if place_order.count() > 0:
            place_order.click(timeout=20000)
            page.wait_for_timeout(8000)
            text_after = page.locator("body").inner_text(timeout=15000)

        if any(token in text_after.lower() for token in ["thank you", "thanks for your order", "in library", "owned", "謝謝", "已擁有"]):
            return ClaimResult(freebie, "claimed", "領取完成")
        return ClaimResult(freebie, "needs_manual", "Epic checkout 狀態不明")
    except PlaywrightTimeoutError as exc:
        return ClaimResult(freebie, "failed", f"逾時：{exc}")
    except Exception as exc:
        return ClaimResult(freebie, "failed", str(exc))
    finally:
        page.close()


def open_for_manual_claim(context: BrowserContext, freebies: list[Freebie]) -> list[ClaimResult]:
    results: list[ClaimResult] = []
    for freebie in freebies:
        page = context.new_page()
        page.goto(freebie.url, wait_until="domcontentloaded", timeout=90000)
        results.append(ClaimResult(freebie, "needs_manual", "Epic 需要手動通過驗證/領取，已開啟商品頁"))
    return results
