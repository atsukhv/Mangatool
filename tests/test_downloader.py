"""Tests for downloader parsing and filesystem helpers."""

from io import BytesIO

import pytest
from bs4 import BeautifulSoup

from core.downloader import (
    _collect_download_links,
    _download_file,
    _parse_chapter_count,
    _parse_name,
    _safe_dirname,
)


def test_page_metadata_parsing() -> None:
    soup = BeautifulSoup(
        '<a class="title_top_a">Манга (Manga)</a>'
        '<td class="item2"><h2><b>Глав: 42</b></h2></td>',
        "lxml",
    )

    assert _parse_name(soup) == "Манга"
    assert _parse_chapter_count(soup) == 42


def test_download_links_are_returned_in_chapter_order() -> None:
    soup = BeautifulSoup(
        '<a href="download.php?id=2">chapter-2.zip</a>'
        '<a href="download.php?id=1">chapter-1.zip</a>',
        "lxml",
    )

    assert _collect_download_links(soup) == [
        ("chapter-1.zip", "download.php?id=1"),
        ("chapter-2.zip", "download.php?id=2"),
    ]


@pytest.mark.parametrize(
    ("name", "expected"),
    [("bad:name?", "bad_name_"), ("...", "Unknown"), ("", "Unknown")],
)
def test_safe_dirname(name: str, expected: str) -> None:
    assert _safe_dirname(name) == expected


class _Response:
    def __init__(self, chunks, error: Exception | None = None) -> None:
        self._chunks = chunks
        self._error = error

    def __enter__(self):
        return self

    def __exit__(self, *args) -> None:
        return None

    def raise_for_status(self) -> None:
        if self._error:
            raise self._error

    def iter_bytes(self):
        yield from self._chunks


class _Client:
    def __init__(self, response: _Response) -> None:
        self.response = response

    def stream(self, method: str, url: str) -> _Response:
        assert method == "GET"
        return self.response


def test_download_file_replaces_destination_atomically(tmp_path) -> None:
    destination = tmp_path / "chapter.zip"
    client = _Client(_Response([b"abc", b"def"]))

    _download_file(client, "https://example/chapter", destination)  # type: ignore[arg-type]

    assert destination.read_bytes() == b"abcdef"
    assert not (tmp_path / "chapter.zip.part").exists()


def test_download_file_removes_partial_file_on_failure(tmp_path) -> None:
    destination = tmp_path / "chapter.zip"
    client = _Client(_Response([BytesIO().getvalue()], RuntimeError("failed")))

    with pytest.raises(RuntimeError, match="failed"):
        _download_file(client, "https://example/chapter", destination)  # type: ignore[arg-type]

    assert not destination.exists()
    assert not (tmp_path / "chapter.zip.part").exists()
