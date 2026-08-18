"""
core/models.py
Модели данных приложения.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class MangaInfo:
    """Metadata and download links for a manga title."""

    url: str
    name: str
    total_chapters: int
    download_links: list[tuple[str, str]] = field(default_factory=list)

    @property
    def info_url(self) -> str:
        """Return the public information-page URL."""
        return self.url.replace("/download/", "/manga/")


@dataclass
class DownloadConfig:
    """Options controlling which chapters are downloaded and where."""

    manga: MangaInfo
    save_folder: Path
    start_chapter: int = 1
    end_chapter: int | None = None
    skip_chapters: set[int] = field(default_factory=set)

    def __post_init__(self) -> None:
        """Normalize the chapter range and reject invalid values."""
        if self.end_chapter is None or self.end_chapter == 0:
            self.end_chapter = self.manga.total_chapters or self.start_chapter
        if self.start_chapter < 1:
            raise ValueError("Номер начальной главы должен быть положительным")
        if self.end_chapter < self.start_chapter:
            raise ValueError("Конечная глава не может быть меньше начальной")

    @property
    def chapters_to_download(self) -> list[int]:
        """Return chapter numbers after applying the skip list."""
        end = self.end_chapter or self.start_chapter
        return [
            i for i in range(self.start_chapter, end + 1) if i not in self.skip_chapters
        ]

    @staticmethod
    def parse_skip(raw: str) -> set[int]:
        """Parse a comma-separated list of positive chapter numbers."""
        result: set[int] = set()
        for part in raw.replace(" ", "").split(","):
            try:
                chapter = int(part)
                if chapter > 0:
                    result.add(chapter)
            except ValueError:
                pass
        return result


@dataclass
class ProcessConfig:
    """Paths and cleanup rules used during post-processing."""

    source_folder: Path
    output_folder: Path
    files_to_delete: list[str] = field(default_factory=list)
    names_json: Path | None = None
