from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from playwright.sync_api import BrowserContext, sync_playwright

from .config import AppConfig


@contextmanager
def browser_context(config: AppConfig) -> Iterator[BrowserContext]:
    config.browser_profile_dir.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        launch_options = {
            "user_data_dir": str(config.browser_profile_dir),
            "headless": config.headless,
            "locale": config.locale,
            "viewport": {"width": 1365, "height": 900},
        }
        if config.browser_executable_path:
            launch_options["executable_path"] = str(config.browser_executable_path)
        context = p.chromium.launch_persistent_context(**launch_options)
        existing_pages = list(context.pages)
        if existing_pages:
            try:
                existing_pages[0].goto("about:blank", wait_until="domcontentloaded", timeout=10000)
            except Exception:
                pass
        for page in existing_pages[1:]:
            try:
                page.close()
            except Exception:
                pass
        try:
            yield context
        finally:
            context.close()
