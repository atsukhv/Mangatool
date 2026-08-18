"""
core/downloader.py
Скачивание глав манги с manga-chan.

Схема:
1. /manga/ страница  → название, количество глав (curl_cffi)
2. /download/ страница → список (filename, id) (curl_cffi)
3. dl.manga-chan.me/engine/download.php?id=X → скачать zip (httpx)
"""

from __future__ import annotations

import os
import platform
import re
from collections.abc import Callable
from pathlib import Path

import httpx
from bs4 import BeautifulSoup
from curl_cffi import requests as cffi_requests
from loguru import logger

from core.models import DownloadConfig, MangaInfo

ProgressCallback = Callable[[int, int, str], None]


def _get_session() -> cffi_requests.Session:
    """Create and warm up a browser-impersonating HTTP session."""
    session = cffi_requests.Session(impersonate="chrome120")
    try:
        session.get("https://manga-chan.me/", verify=False, timeout=15)
    except Exception as exc:
        logger.debug(f"Не удалось прогреть HTTP-сессию: {exc}")
    return session


# ── PUBLIC API ─────────────────────────────────────────────────────────────


def fetch_manga_info(url: str) -> MangaInfo:
    """
    Парсит /manga/ страницу → название + количество глав.
    Парсит /download/ страницу → список (filename, chapter_id).
    """
    info_url = _to_manga_url(url)
    download_url = _to_download_url(url)
    session = _get_session()

    # 1. Страница манги — название и количество глав
    logger.info(f"Парсинг инфо: {info_url}")
    resp = session.get(info_url, verify=False, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")
    name = _parse_name(soup)
    count = _parse_chapter_count(soup)

    # 2. Страница скачивания — ссылки с ID
    logger.info(f"Парсинг ссылок: {download_url}")
    resp2 = session.get(download_url, verify=False, timeout=30)
    resp2.raise_for_status()
    soup2 = BeautifulSoup(resp2.text, "lxml")
    links = _collect_download_links(soup2)

    logger.info(f"Найдено: «{name}», глав: {count}, ссылок: {len(links)}")
    return MangaInfo(
        url=info_url, name=name, total_chapters=count, download_links=links
    )


def download_chapters(
    config: DownloadConfig,
    on_progress: ProgressCallback | None = None,
    on_cancel: Callable[[], bool] | None = None,
) -> int:
    """Скачивает главы согласно DownloadConfig."""
    manga_folder = config.save_folder / _safe_dirname(config.manga.name)
    existing = _prepare_folder(manga_folder)
    chapters_set = set(config.chapters_to_download)

    all_links = config.manga.download_links
    if not all_links:
        logger.warning("Ссылки не найдены — попробуй выполнить поиск заново")
        return 0

    # Фильтруем по нужным главам (индекс = номер главы)
    filtered = [
        (idx, filename, href)
        for idx, (filename, href) in enumerate(all_links, 1)
        if idx in chapters_set
    ]
    total = len(filtered)
    logger.info(f"К загрузке: {total} глав → {manga_folder}")

    downloaded = 0

    with httpx.Client(
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:152.0) "
                "Gecko/20100101 Firefox/152.0"
            )
        },
        follow_redirects=True,
        timeout=60.0,
        verify=False,
    ) as client:
        # Прогреваем куки
        client.get("https://manga-chan.me/")

        for i, (_chapter_num, filename, href) in enumerate(filtered, 1):
            if on_cancel and on_cancel():
                logger.info("Загрузка отменена")
                break

            filename = filename.strip()
            if not filename.endswith(".zip"):
                filename += ".zip"

            if filename in existing:
                logger.debug(f"Пропуск: {filename}")
                if on_progress:
                    on_progress(i, total, filename)
                continue

            try:
                _download_file(client, href, manga_folder / filename)
                existing.add(filename)
                downloaded += 1
                logger.info(f"[{i}/{total}] ✓ {filename}")
            except Exception as exc:
                logger.error(f"[{i}/{total}] ✗ {filename}: {exc}")
            finally:
                if on_progress:
                    on_progress(i, total, filename)

    return downloaded


def get_default_folder(subfolder: str = "MangaTool") -> Path:
    """Return the platform-specific download folder, creating it if needed."""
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


def _to_manga_url(url: str) -> str:
    return url.replace("/download/", "/manga/")


def _to_download_url(url: str) -> str:
    return url.replace("/manga/", "/download/")


def _safe_dirname(name: str) -> str:
    safe_name = re.sub(r'[<>:"/\\|?*]', "_", name).strip().rstrip(". ")
    return safe_name or "Unknown"


def _prepare_folder(folder: Path) -> set[str]:
    folder.mkdir(parents=True, exist_ok=True)
    return {f.name for f in folder.iterdir() if f.is_file()}


def _parse_name(soup: BeautifulSoup) -> str:
    tag = soup.select_one("a.title_top_a")
    if tag:
        return re.sub(r"\s*\(.*?\)\s*", "", tag.get_text(strip=True)).strip()
    logger.warning("Имя манги не найдено")
    return "Unknown"


def _parse_chapter_count(soup: BeautifulSoup) -> int:
    tag = soup.select_one("td.item2 h2 b")
    if tag:
        m = re.search(r"(\d+)", tag.get_text())
        return int(m.group(1)) if m else 0
    logger.warning("Количество глав не найдено")
    return 0


def _collect_download_links(soup: BeautifulSoup) -> list[tuple[str, str]]:
    """
    Собирает ссылки вида:
      <a href="https://dl.manga-chan.me/engine/download.php?id=866200">chelovek-benzopila-97.zip</a>

    Возвращает список (filename, href) в порядке возрастания глав.
    Сайт отдаёт в обратном порядке — разворачиваем через insert(0).
    """
    links = []
    for tag in soup.find_all("a", href=True):
        href = tag["href"]
        if "download.php?id=" in href:
            filename = tag.get_text(strip=True)
            links.insert(0, (filename, href))
    logger.debug(f"Собрано ссылок: {len(links)}")
    return links


def _download_file(client: httpx.Client, url: str, dest: Path) -> None:
    """Download a file atomically so failed transfers leave no final ZIP."""
    temporary = dest.with_suffix(f"{dest.suffix}.part")
    try:
        with client.stream("GET", url) as response:
            response.raise_for_status()
            with temporary.open("wb") as output:
                for chunk in response.iter_bytes():
                    output.write(chunk)
        temporary.replace(dest)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
