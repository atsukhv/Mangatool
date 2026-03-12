"""
core/scraper.py
Парсинг названий глав с manga-chan.

HTML: <a>Том 1&nbsp;&nbsp;Глава 0 &nbsp;&nbsp;Название</a>
После inner_text: "Том 1\u00a0\u00a0Глава 0 \u00a0\u00a0Название"
Разделитель между полями нестабилен — микс пробелов и &nbsp;
Решение: заменяем все \u00a0 на пробел, схлопываем 2+ пробелов в ‹SEP›
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from loguru import logger
from playwright.async_api import Page

from core.browser import browser_page

ChaptersMap = dict[str, list[dict[str, str]]]

_SEP = "\x00"  # временный разделитель после нормализации

# После нормализации строка: "Том<SEP>1<SEP>Глава<SEP>0<SEP>Название"
_ENTRY_RE = re.compile(
    r"Том" + _SEP + r"(\d+)" + _SEP +
    r"Глава" + _SEP + r"(\d+(?:\.\d+)?)" + _SEP +
    r"(.*)",
    re.IGNORECASE
)


def _normalize(text: str) -> str:
    """
    'Том 1\u00a0\u00a0Глава 0 \u00a0\u00a0Название'
    → 'Том\x001\x00Глава\x000\x00Название'
    """
    # 1. &nbsp; → обычный пробел
    text = text.replace("\u00a0", " ")
    # 2. Схлопываем 2+ пробелов в разделитель
    text = re.sub(r" {2,}", _SEP, text)
    # 3. Убираем одиночные пробелы внутри "Том 1" → "Том\x001"
    #    (пробел между словом и числом тоже заменяем)
    text = re.sub(r"(Том|Глава) (\d)", lambda m: m.group(1) + _SEP + m.group(2), text)
    return text.strip()


async def fetch_chapter_names(url: str, save_to: Path | None = None) -> ChaptersMap:
    async with browser_page(url, headless=True) as page:
        chapters = await _parse_links(page)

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
    if not json_path or not json_path.exists():
        return {}
    return json.loads(json_path.read_text(encoding="utf-8"))


def get_chapter_title(chapters: ChaptersMap, volume: int, chapter: str) -> str:
    for entry in chapters.get(f"Volume {volume}", []):
        if entry.get("Chapter") == chapter:
            return entry.get("Title") or chapter
    return chapter


async def _parse_links(page: Page) -> ChaptersMap:
    links = await page.locator("div.manga2 a").all()
    result: ChaptersMap = {}
    parsed = 0

    for link in links:
        raw = (await link.inner_text()).strip()
        text = _normalize(raw)

        m = _ENTRY_RE.match(text)
        if not m:
            logger.debug(f"Не распознана: {repr(raw)}")
            continue

        volume_num  = m.group(1)
        chapter_num = m.group(2)
        title       = _clean_title(m.group(3).replace(_SEP, " ").strip())

        result.setdefault(f"Volume {volume_num}", []).append({
            "Chapter": chapter_num,
            "Title":   title,
        })
        parsed += 1

    logger.debug(f"Разобрано: {parsed}")
    return result


def _clean_title(title: str) -> str:
    return re.sub(r"\d{4}-\d{2}-\d{2}", "", title).strip()