"""
core/scraper.py
Парсинг названий глав с manga-chan.
curl_cffi обходит Cloudflare, bs4 парсит HTML.
Playwright не используется.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from bs4 import BeautifulSoup
from curl_cffi import requests
from loguru import logger

ChaptersMap = dict[str, list[dict[str, str]]]

_SEP = "\x00"

_ENTRY_RE = re.compile(
    r"Том"
    + _SEP
    + r"(\d+)"
    + _SEP
    + r"Глава"
    + _SEP
    + r"(\d*(?:\.\d+)?)?"
    + r"(?:"
    + _SEP
    + r"(.*))?$",
    re.IGNORECASE,
)


def fetch_chapter_names(url: str, save_to: Path | None = None) -> ChaptersMap:
    """Загружает страницу манги и возвращает карту томов → глав."""
    url = _to_manga_url(url)
    logger.info(f"Парсинг глав: {url}")

    session = requests.Session(impersonate="chrome120")
    response = session.get(url, verify=False)
    response.raise_for_status()

    chapters = _parse_html(response.text)
    total = sum(len(v) for v in chapters.values())
    logger.info(f"Распарсено томов: {len(chapters)}, глав: {total}")

    if save_to:
        save_to.parent.mkdir(parents=True, exist_ok=True)
        save_to.write_text(
            json.dumps(chapters, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        logger.info(f"Сохранено: {save_to}")

    return chapters


def load_chapter_names(json_path: Path) -> ChaptersMap:
    """Load a previously saved chapter map, or return an empty map."""
    if not json_path or not json_path.exists():
        return {}
    return json.loads(json_path.read_text(encoding="utf-8"))


def get_chapter_title(chapters: ChaptersMap, volume: int, chapter: str) -> str:
    """Find the display title for a volume/chapter pair."""
    for entry in chapters.get(f"Volume {volume}", []):
        if entry.get("Chapter") == chapter:
            return entry.get("Title") or chapter
    return chapter


def _to_manga_url(url: str) -> str:
    return url.replace("/download/", "/manga/")


def _normalize(text: str) -> str:
    text = text.replace("\u00a0", " ")
    text = re.sub(r" {2,}", _SEP, text)
    text = re.sub(r"(Том|Глава) (\d)", lambda m: m.group(1) + _SEP + m.group(2), text)
    return text.strip()


def _clean_title(title: str) -> str:
    return re.sub(r"\d{4}-\d{2}-\d{2}", "", title).strip()


def _parse_html(html: str) -> ChaptersMap:
    soup = BeautifulSoup(html, "lxml")
    result: ChaptersMap = {}
    parsed = 0

    for link in soup.find_all("a"):
        raw = link.get_text(" ", strip=True)
        if "Том" not in raw or "Глава" not in raw:
            continue

        m = _ENTRY_RE.match(_normalize(raw))
        if not m:
            logger.debug(f"Не распознана: {raw!r}")
            continue

        volume_num = m.group(1)
        chapter_num = m.group(2) or "0"
        title = _clean_title((m.group(3) or "").replace(_SEP, " ").strip())
        if not title:
            title = f"Глава {chapter_num}"

        result.setdefault(f"Volume {volume_num}", []).append(
            {
                "Chapter": chapter_num,
                "Title": title,
            }
        )
        parsed += 1

    logger.debug(f"Разобрано: {parsed}")
    return result
