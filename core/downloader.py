"""
core/downloader.py
Скачивание глав манги с manga-chan.
"""
from __future__ import annotations

import os
import platform
import re
from collections.abc import Callable
from pathlib import Path

from loguru import logger
from playwright.async_api import Page

from core.browser import browser_page
from core.models import DownloadConfig, MangaInfo

ProgressCallback = Callable[[int, int, str], None]

_DOWNLOAD_LINK_SELECTOR = 'a[href*="engine/download.php?id="]'
_NAME_SELECTOR = "a.title_top_a"
_COUNT_SELECTOR = "td.item2 h2 b"


async def fetch_manga_info(url: str) -> MangaInfo:
    """Открывает страницу манги и возвращает MangaInfo."""
    info_url = _to_info_url(url)
    async with browser_page(info_url, headless=True) as page:
        name = await _parse_name(page)
        count = await _parse_chapter_count(page)

    logger.info(f"Найдено: «{name}», глав: {count}")
    return MangaInfo(url=info_url, name=name, total_chapters=count)


async def download_chapters(
    config: DownloadConfig,
    on_progress: ProgressCallback | None = None,
    on_cancel: Callable[[], bool] | None = None,
) -> int:
    """
    Скачивает главы согласно DownloadConfig.
    Страница /download/ грузится через domcontentloaded (не networkidle) —
    иначе зависает на сайтах с постоянными фоновыми запросами.
    """
    download_url = _to_download_url(config.manga.url)

    manga_folder = config.save_folder / _safe_dirname(config.manga.name)
    existing = _prepare_folder(manga_folder)
    chapters_set = set(config.chapters_to_download)
    downloaded = 0

    # domcontentloaded вместо networkidle — страница скачивания не достигает
    # networkidle из-за постоянных счётчиков/трекеров на сайте
    async with browser_page(
        download_url,
        headless=True,
        wait_until="domcontentloaded",
        timeout=30_000,
    ) as page:
        # Ждём пока появятся ссылки на скачивание
        try:
            await page.wait_for_selector(
                _DOWNLOAD_LINK_SELECTOR,
                state="attached",
                timeout=15_000,
            )
        except Exception:
            logger.warning("Ссылки на скачивание не появились за 15с — пробуем продолжить")

        links = await _collect_links(page)
        filtered = [(idx, link) for idx, link in enumerate(links, 1) if idx in chapters_set]
        total = len(filtered)
        logger.info(f"К загрузке: {total} глав → {manga_folder}")

        for i, (chapter_num, link) in enumerate(filtered, 1):
            if on_cancel and on_cancel():
                logger.info("Загрузка отменена пользователем")
                break

            filename = await link.inner_text()

            if filename in existing:
                logger.debug(f"Пропуск (уже есть): {filename}")
                if on_progress:
                    on_progress(i, total, filename)
                continue

            try:
                await _download_one(page, link, manga_folder, existing)
                downloaded += 1
                logger.info(f"[{i}/{total}] ✓ {filename}")
            except Exception as exc:
                logger.error(f"[{i}/{total}] ✗ {filename}: {exc}")
            finally:
                if on_progress:
                    on_progress(i, total, filename)

    return downloaded


def get_default_folder(subfolder: str = "MangaTool") -> Path:
    """Возвращает ~/Downloads/MangaTool, создаёт если нет."""
    system = platform.system()
    if system == "Windows":
        base = Path(os.environ.get("USERPROFILE", "~")).expanduser() / "Downloads"
    elif system == "Darwin":
        base = Path.home() / "Downloads"
    else:
        base = Path.home() / "Загрузки"
        if not base.exists():
            base = Path.home() / "Downloads"

    path = base / subfolder
    path.mkdir(parents=True, exist_ok=True)
    return path


# ── INTERNALS ──────────────────────────────────────────────────────────────


def _to_info_url(url: str) -> str:
    return url.replace("/download/", "/manga/")


def _to_download_url(url: str) -> str:
    return url.replace("/manga/", "/download/")


def _safe_dirname(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*]', "_", name).strip()


def _prepare_folder(folder: Path) -> set[str]:
    folder.mkdir(parents=True, exist_ok=True)
    return {f.name for f in folder.iterdir() if f.is_file()}


async def _parse_name(page: Page) -> str:
    try:
        loc = page.locator(_NAME_SELECTOR).first
        await loc.wait_for(state="visible", timeout=5_000)
        raw = (await loc.inner_text()).strip()
        return re.sub(r"\s*\(.*?\)\s*", "", raw).strip()
    except Exception:
        logger.warning("Имя манги не найдено")
        return "Unknown"


async def _parse_chapter_count(page: Page) -> int:
    try:
        loc = page.locator(_COUNT_SELECTOR).first
        await loc.wait_for(state="visible", timeout=5_000)
        text = await loc.inner_text()
        match = re.search(r"(\d+)", text)
        return int(match.group(1)) if match else 0
    except Exception:
        logger.warning("Количество глав не найдено")
        return 0


async def _collect_links(page: Page) -> list:
    """Сайт отдаёт ссылки в обратном порядке — разворачиваем через insert(0)."""
    raw = page.locator(_DOWNLOAD_LINK_SELECTOR)
    count = await raw.count()
    links = []
    for i in range(count):
        links.insert(0, raw.nth(i))
    return links


async def _download_one(page: Page, link, folder: Path, existing: set[str]) -> None:
    filename = await link.inner_text()
    async with page.expect_download() as dl_info:
        await link.click()
    download = await dl_info.value
    await download.save_as(folder / filename)
    existing.add(filename)