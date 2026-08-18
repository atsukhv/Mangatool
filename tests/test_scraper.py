"""Tests for chapter-name parsing."""

import json

from core.scraper import _parse_html, get_chapter_title, load_chapter_names


def test_parse_html_extracts_titles_and_removes_dates() -> None:
    html = """
    <a>Том 2  Глава 10  Хорошая глава 2026-01-30</a>
    <a>Том 2  Глава 11</a>
    <a>Не глава</a>
    """

    assert _parse_html(html) == {
        "Volume 2": [
            {"Chapter": "10", "Title": "Хорошая глава"},
            {"Chapter": "11", "Title": "Глава 11"},
        ]
    }


def test_load_and_find_chapter_name(tmp_path) -> None:
    path = tmp_path / "names.json"
    path.write_text(
        json.dumps({"Volume 1": [{"Chapter": "2", "Title": "Начало"}]}),
        encoding="utf-8",
    )

    chapters = load_chapter_names(path)

    assert get_chapter_title(chapters, 1, "2") == "Начало"
    assert get_chapter_title(chapters, 1, "3") == "3"


def test_load_missing_chapter_file_returns_empty_map(tmp_path) -> None:
    assert load_chapter_names(tmp_path / "missing.json") == {}
