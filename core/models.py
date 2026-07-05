"""
core/models.py
Модели данных приложения.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class MangaInfo:
    url: str
    name: str
    total_chapters: int
    download_links: list[tuple[str, str]] = field(default_factory=list)

    @property
    def info_url(self) -> str:
        return self.url.replace("/download/", "/manga/")


@dataclass
class DownloadConfig:
    manga: MangaInfo
    save_folder: Path
    start_chapter: int = 1
    end_chapter: int | None = None
    skip_chapters: set[int] = field(default_factory=set)

    def __post_init__(self):
        if self.end_chapter is None or self.end_chapter == 0:
            self.end_chapter = self.manga.total_chapters or self.start_chapter

    @property
    def chapters_to_download(self) -> list[int]:
        end = self.end_chapter or self.start_chapter
        return [
            i for i in range(self.start_chapter, end + 1) if i not in self.skip_chapters
        ]

    @staticmethod
    def parse_skip(raw: str) -> set[int]:
        result = set()
        for part in raw.replace(" ", "").split(","):
            try:
                result.add(int(part))
            except ValueError:
                pass
        return result


@dataclass
class ProcessConfig:
    source_folder: Path
    output_folder: Path
    files_to_delete: list[str] = field(default_factory=list)
    names_json: Path | None = None
