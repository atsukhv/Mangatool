"""
core/models.py
Модели данных приложения. Никакой логики — только структуры.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class MangaInfo:
    """Информация о манге, полученная после поиска."""
    url: str
    name: str
    total_chapters: int

    @property
    def download_url(self) -> str:
        return self.url.replace("/manga/", "/download/")

    @property
    def info_url(self) -> str:
        return self.url.replace("/download/", "/manga/")


@dataclass
class DownloadConfig:
    """Параметры сессии скачивания."""
    manga: MangaInfo
    save_folder: Path
    start_chapter: int = 1
    end_chapter: int | None = None
    skip_chapters: set[int] = field(default_factory=set)

    def __post_init__(self):
        if self.end_chapter is None:
            self.end_chapter = self.manga.total_chapters

    @property
    def chapters_to_download(self) -> list[int]:
        return [
            i for i in range(self.start_chapter, self.end_chapter + 1)
            if i not in self.skip_chapters
        ]

    @staticmethod
    def parse_skip(raw: str) -> set[int]:
        """Парсит строку '3, 7, 12' в set {3, 7, 12}."""
        result = set()
        for part in raw.replace(" ", "").split(","):
            try:
                result.add(int(part))
            except ValueError:
                pass
        return result


@dataclass
class ProcessConfig:
    """Параметры обработки после скачивания."""
    source_folder: Path
    output_folder: Path
    files_to_delete: list[str] = field(default_factory=list)
    names_json: Path | None = None
