"""Tests for archive post-processing."""

import zipfile

import pytest

from core.models import ProcessConfig
from core.processor import (
    MangaProcessor,
    _extract_zip,
    _make_chapter_folder,
    _parse_archive_name,
)


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("manga_v2_ch15.zip", (2, "15")),
        ("manga_v2_ch15_extra.zip", (2, "15")),
        ("readme.txt", None),
    ],
)
def test_parse_archive_name(name: str, expected: tuple[int, str] | None) -> None:
    assert _parse_archive_name(name) == expected


def test_make_chapter_folder_sanitizes_title(tmp_path) -> None:
    folder = _make_chapter_folder(tmp_path, 1, "2", "bad:/title. ")

    assert folder.name == "2. bad__title"
    assert folder.is_dir()


def test_extract_zip_extracts_regular_members(tmp_path) -> None:
    archive = tmp_path / "safe.zip"
    destination = tmp_path / "output"
    destination.mkdir()
    with zipfile.ZipFile(archive, "w") as zip_file:
        zip_file.writestr("pages/1.txt", "page")

    _extract_zip(archive, destination)

    assert (destination / "pages" / "1.txt").read_text() == "page"


def test_extract_zip_rejects_path_traversal(tmp_path) -> None:
    archive = tmp_path / "unsafe.zip"
    destination = tmp_path / "output"
    destination.mkdir()
    with zipfile.ZipFile(archive, "w") as zip_file:
        zip_file.writestr("../escaped.txt", "bad")

    with pytest.raises(ValueError, match="Небезопасный путь"):
        _extract_zip(archive, destination)

    assert not (tmp_path / "escaped.txt").exists()


def test_organize_does_not_delete_configured_junk(tmp_path) -> None:
    archive = tmp_path / "manga_v1_ch1.zip"
    with zipfile.ZipFile(archive, "w") as zip_file:
        zip_file.writestr("junk.txt", "inspect me first")
    processor = MangaProcessor(
        ProcessConfig(tmp_path, tmp_path, files_to_delete=["junk.txt"])
    )

    processor.organize()

    junk = tmp_path / "Том 1" / "1. 1" / "junk.txt"
    assert junk.exists()

    processor.cleanup()
    assert not junk.exists()
