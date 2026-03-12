"""
gui/app.py
Главное окно приложения на базе pywebview.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import json
from pathlib import Path

import webview
from loguru import logger

from core.downloader import fetch_manga_info, download_chapters, get_default_folder
from core.models import DownloadConfig, ProcessConfig
from core.processor import MangaProcessor
from gui.bridge import AsyncBridge

ASSETS_DIR = Path(__file__).parent.parent / "assets"


def _get_configs_dir() -> Path:
    """
    Папка с конфигами в Документах пользователя — одинаково на всех платформах.
    Windows : ~/Documents/MangaToolConfigs
    macOS   : ~/Documents/MangaToolConfigs
    Linux   : ~/Documents/MangaToolConfigs  (или ~/ если Documents нет)
    """
    import platform
    import os
    system = platform.system()
    if system == "Windows":
        base = Path(os.environ.get("USERPROFILE", Path.home())) / "Documents"
    else:
        base = Path.home() / "Documents"
        if not base.exists():
            base = Path.home()
    configs = base / "MangaToolConfigs"
    configs.mkdir(parents=True, exist_ok=True)
    return configs


CONFIGS_DIR = _get_configs_dir()


class MangaToolAPI:

    def __init__(self, bridge: AsyncBridge, window) -> None:
        self._bridge = bridge
        self._window = window
        self._current_manga = None
        self._is_cancelled = False

    # ── JS -> Python ───────────────────────────────────────────────────────

    def search(self, url: str) -> None:
        logger.info(f"Поиск: {url}")
        self._bridge.run(
            fetch_manga_info(url),
            on_success=self._on_search_done,
            on_error=self._on_error,
        )

    def download(self, params: dict) -> None:
        if not self._current_manga:
            self._send("onError", "Сначала выполните поиск")
            return

        config = DownloadConfig(
            manga=self._current_manga,
            save_folder=Path(params.get("folder") or get_default_folder()),
            start_chapter=int(params.get("from", 1)),
            end_chapter=int(params.get("to", self._current_manga.total_chapters)),
            skip_chapters=DownloadConfig.parse_skip(params.get("skip", "")),
        )
        self._is_cancelled = False

        async def _run():
            return await download_chapters(
                config,
                on_progress=self._on_download_progress,
                on_cancel=lambda: self._is_cancelled,
            )

        self._bridge.run(
            _run(),
            on_success=lambda n: self._send("onDownloadDone", n),
            on_error=self._on_error,
        )

    def sort(self, params: dict) -> None:
        base_folder = Path(params.get("folder") or get_default_folder())
        manga_name  = params.get("manga_name", "").strip()
        config_name = params.get("config_name", "")
        files_to_delete = self._load_delete_patterns(config_name)

        source_folder = base_folder / manga_name if manga_name else base_folder
        logger.info(f"Сортировка из: {source_folder}")

        # JSON с названиями глав кладём рядом с папкой манги
        names_json = source_folder / "names.json"

        process_config = ProcessConfig(
            source_folder=source_folder,
            output_folder=source_folder,
            files_to_delete=files_to_delete,
            names_json=names_json,
        )
        processor = MangaProcessor(process_config)

        async def _run():
            # Если есть URL манги — парсим названия глав перед сортировкой
            if self._current_manga:
                from core.scraper import fetch_chapter_names
                await fetch_chapter_names(
                    self._current_manga.url,
                    save_to=names_json,
                )

            loop = asyncio.get_running_loop()
            with concurrent.futures.ThreadPoolExecutor() as pool:
                await loop.run_in_executor(
                    pool,
                    lambda: processor.run(on_progress=self._on_sort_progress),
                )
            return True

        self._bridge.run(
            _run(),
            on_success=lambda _: self._send("onSortDone", None),
            on_error=self._on_error,
        )

    def cancel(self) -> None:
        self._is_cancelled = True

    def choose_folder(self) -> None:
        paths = self._window.create_file_dialog(webview.FOLDER_DIALOG)
        if paths:
            self._send("onFolderChosen", paths[0])

    def get_configs(self) -> list[str]:
        CONFIGS_DIR.mkdir(exist_ok=True)
        return [
            f.stem for f in CONFIGS_DIR.iterdir()
            if f.is_file() and f.suffix == ".txt" and f.stem != "template"
        ]

    def get_config_content(self, name: str) -> str:
        path = CONFIGS_DIR / f"{name}.txt"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def save_config(self, name: str, content: str) -> None:
        CONFIGS_DIR.mkdir(exist_ok=True)
        (CONFIGS_DIR / f"{name}.txt").write_text(content, encoding="utf-8")
        logger.info(f"Конфиг сохранён: {name}")
        self._send("onConfigsSaved", self.get_configs())

    # ── Callbacks (Python -> JS) ───────────────────────────────────────────

    def _on_search_done(self, manga_info) -> None:
        self._current_manga = manga_info
        self._send("onSearchDone", {
            "name": manga_info.name,
            "total": manga_info.total_chapters,
        })

    def _on_download_progress(self, done: int, total: int, filename: str) -> None:
        self._send("onProgress", {"done": done, "total": total, "label": filename})

    def _on_sort_progress(self, done: int, total: int, label: str) -> None:
        self._send("onProgress", {"done": done, "total": total, "label": label})

    def _on_error(self, exc: Exception) -> None:
        self._send("onError", str(exc))

    def _send(self, event: str, payload=None) -> None:
        js = f"window.dispatchMangaEvent({json.dumps(event)}, {json.dumps(payload)})"
        try:
            self._window.evaluate_js(js)
            logger.debug(f"JS <- {event}: {payload}")
        except Exception as exc:
            logger.error(f"JS event failed ({event}): {exc}")

    @staticmethod
    def _load_delete_patterns(config_name: str) -> list[str]:
        if not config_name:
            return []
        path = CONFIGS_DIR / f"{config_name}.txt"
        if not path.exists():
            return []
        return [
            line.strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.startswith("#")
        ]


def run_app() -> None:
    bridge = AsyncBridge()
    bridge.start()

    html_path = ASSETS_DIR / "ui.html"
    if not html_path.exists():
        raise FileNotFoundError(f"Не найден UI: {html_path}")

    window = webview.create_window(
        title="Manga Tool",
        url=str(html_path),
        width=1100,
        height=840,
        resizable=True,
        min_size=(1000, 780),
        background_color="#0e0d0c",
    )

    api = MangaToolAPI(bridge=bridge, window=window)
    window.expose(
        api.search,
        api.download,
        api.sort,
        api.cancel,
        api.choose_folder,
        api.get_configs,
        api.get_config_content,
        api.save_config,
    )

    webview.start()
    bridge.stop()