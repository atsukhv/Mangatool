"""Tests for application data models."""

from pathlib import Path

import pytest

from core.models import DownloadConfig, MangaInfo


@pytest.fixture
def manga() -> MangaInfo:
    """Return metadata suitable for chapter-range tests."""
    return MangaInfo("https://example/manga/title", "Title", 5)


def test_download_config_uses_total_as_default_end(manga: MangaInfo) -> None:
    config = DownloadConfig(manga=manga, save_folder=Path("downloads"))

    assert config.end_chapter == 5
    assert config.chapters_to_download == [1, 2, 3, 4, 5]


def test_download_config_applies_skip_list(manga: MangaInfo) -> None:
    config = DownloadConfig(
        manga=manga,
        save_folder=Path("downloads"),
        start_chapter=2,
        end_chapter=5,
        skip_chapters={3, 5},
    )

    assert config.chapters_to_download == [2, 4]


@pytest.mark.parametrize(
    ("start", "end"),
    [(0, 2), (-1, 2), (3, 2)],
)
def test_download_config_rejects_invalid_ranges(
    manga: MangaInfo, start: int, end: int
) -> None:
    with pytest.raises(ValueError):
        DownloadConfig(manga, Path("downloads"), start, end)


def test_parse_skip_ignores_invalid_and_non_positive_values() -> None:
    assert DownloadConfig.parse_skip("1, 2,abc, -3, 0,,5") == {1, 2, 5}


def test_info_url_converts_download_url() -> None:
    manga = MangaInfo("https://example/download/title", "Title", 1)

    assert manga.info_url == "https://example/manga/title"
