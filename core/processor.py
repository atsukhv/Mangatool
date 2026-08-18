"""
core/processor.py
Постобработка скачанной манги:
  - распаковка архивов по томам/главам
  - удаление мусорных файлов
  - конвертация AVIF → PNG

Объединяет бывшие extract_and_sort.py и cleanup.py.
Логика сохранена, но теперь это один связный класс вместо разрозненных функций.
"""

from __future__ import annotations

import re
import zipfile
from collections.abc import Callable
from pathlib import Path

import imageio.v3 as iio
from loguru import logger

from core.models import ProcessConfig
from core.scraper import ChaptersMap, get_chapter_title, load_chapter_names

# Прогресс-коллбэк: (done, total, description)
ProgressCallback = Callable[[int, int, str], None]

_ARCHIVE_PATTERN = re.compile(r".+?_v(\d+)_ch(\d+)(?:_.*)?\.zip$", re.IGNORECASE)


class MangaProcessor:
    """
    Отвечает за всё, что происходит с файлами после скачивания.
    Создаётся один раз на сессию обработки.
    """

    def __init__(self, config: ProcessConfig):
        """Initialize a processor for one source/output pair."""
        self.config = config
        self._chapters: ChaptersMap = {}

    def run(self, on_progress: ProgressCallback | None = None) -> None:
        """Run the complete processing pipeline for backwards compatibility."""
        self.organize(on_progress)
        self.cleanup(on_progress)

    def organize(self, on_progress: ProgressCallback | None = None) -> None:
        """Extract, name, sort, and convert downloaded chapters."""
        self._prepare()
        self._sort_and_extract(on_progress)
        self._convert_avif(on_progress)

    def cleanup(self, on_progress: ProgressCallback | None = None) -> None:
        """Delete configured junk files from already organized chapters."""
        self._prepare()
        self._delete_junk(on_progress)

    def _prepare(self) -> None:
        """Load metadata and validate processing directories."""
        self._chapters = (
            load_chapter_names(self.config.names_json) if self.config.names_json else {}
        )
        if not self.config.source_folder.is_dir():
            raise FileNotFoundError(
                f"Папка с архивами не найдена: {self.config.source_folder}"
            )
        self.config.output_folder.mkdir(parents=True, exist_ok=True)

    # ── SORT & EXTRACT ──────────────────────────────────────────────────────

    def _sort_and_extract(self, on_progress: ProgressCallback | None) -> None:
        archives = [f for f in self.config.source_folder.iterdir() if f.is_file()]
        total = len(archives)

        for i, archive in enumerate(archives, 1):
            parsed = _parse_archive_name(archive.name)
            if not parsed:
                logger.debug(f"Пропуск (нераспознанный формат): {archive.name}")
                if on_progress:
                    on_progress(i, total, archive.name)
                continue

            volume_num, chapter_num = parsed
            title = get_chapter_title(self._chapters, volume_num, chapter_num)
            chapter_folder = _make_chapter_folder(
                self.config.output_folder, volume_num, chapter_num, title
            )

            _extract_zip(archive, chapter_folder)
            if on_progress:
                on_progress(i, total, f"Том {volume_num} · Гл. {chapter_num}")

    # ── CLEANUP ─────────────────────────────────────────────────────────────

    def _delete_junk(self, on_progress: ProgressCallback | None) -> None:
        if not self.config.files_to_delete:
            return

        targets = {
            f
            for f in self.config.output_folder.rglob("*")
            if f.is_file() and f.name in self.config.files_to_delete
        }
        total = len(targets)

        for i, path in enumerate(targets, 1):
            try:
                path.unlink()
                logger.debug(f"Удалён: {path.name}")
            except OSError as exc:
                logger.error(f"Не удалось удалить {path}: {exc}")
            if on_progress:
                on_progress(i, total, f"Удаление: {path.name}")

    # ── AVIF CONVERSION ─────────────────────────────────────────────────────

    def _convert_avif(self, on_progress: ProgressCallback | None) -> None:
        avif_files = list(self.config.output_folder.rglob("*.avif"))
        total = len(avif_files)

        for i, avif in enumerate(avif_files, 1):
            png = avif.with_suffix(".png")
            try:
                iio.imwrite(png, iio.imread(avif))
                avif.unlink()
                logger.debug(f"Конвертирован: {avif.name} → {png.name}")
            except Exception as exc:
                logger.error(f"Ошибка конвертации {avif.name}: {exc}")
            if on_progress:
                on_progress(i, total, f"AVIF→PNG: {avif.name}")


# ── HELPERS ────────────────────────────────────────────────────────────────


def _parse_archive_name(name: str) -> tuple[int, str] | None:
    """berserk_v1_ch10.zip → (1, '10')"""
    m = _ARCHIVE_PATTERN.match(name)
    return (int(m.group(1)), m.group(2)) if m else None


def _make_chapter_folder(root: Path, volume: int, chapter: str, title: str) -> Path:
    volume_dir = root / f"Том {volume}"
    volume_dir.mkdir(parents=True, exist_ok=True)

    safe = re.sub(r'[<>:"/\\|?*]', "_", title.strip()).rstrip(" .")
    if not safe:
        safe = f"Chapter {chapter}"

    folder = volume_dir / f"{chapter}. {safe}"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def _extract_zip(archive: Path, dest: Path) -> None:
    """Extract an archive while rejecting paths outside the destination."""
    try:
        with zipfile.ZipFile(archive, "r") as zf:
            root = dest.resolve()
            for member in zf.infolist():
                target = (dest / member.filename).resolve()
                if not target.is_relative_to(root):
                    raise ValueError(
                        f"Небезопасный путь в архиве {archive.name}: {member.filename}"
                    )
            zf.extractall(dest)
    except zipfile.BadZipFile:
        logger.error(f"Битый архив: {archive.name}")
