"""
core/browser.py
Контекстный менеджер для Playwright. Проверен — не трогаем логику.
"""
from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager
from typing import Literal

from playwright.async_api import async_playwright, Page

WaitUntil = Literal["commit", "domcontentloaded", "load", "networkidle"]

_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/121.0.0.0 Safari/537.36"
)


@asynccontextmanager
async def browser_page(
    url: str,
    headless: bool = True,
    force_lang: bool = True,
    wait_until: WaitUntil = "networkidle",
    timeout: int = 30_000,   # увеличен до 30с, страницы с 400 главами грузятся долго
):
    """
    Открывает браузер, переходит на url и отдаёт страницу.
    Гарантированно закрывает браузер при выходе из контекста.
    """
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        context = await browser.new_context(
            user_agent=_USER_AGENT,
            locale="en-GB" if force_lang else "auto",
            java_script_enabled=True,
            bypass_csp=True,
        )
        page = await context.new_page()
        await page.set_extra_http_headers({"Accept-Language": "en-GB,en;q=0.9", "DNT": "1"})
        await page.goto(url, wait_until=wait_until, timeout=timeout)
        try:
            yield page
        finally:
            await browser.close()


async def scroll_page(page: Page, steps: int = 3, delta: int = 500) -> None:
    """Прокручивает страницу вниз для подгрузки контента."""
    for _ in range(steps):
        await page.mouse.wheel(0, delta)
        await asyncio.sleep(1)