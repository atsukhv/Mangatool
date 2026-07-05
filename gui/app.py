"""
gui/app.py - Главное окно приложения на базе pywebview.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import json
import os
import platform
import sys
from pathlib import Path

import webview
from loguru import logger

from core.downloader import fetch_manga_info, download_chapters, get_default_folder
from core.models import DownloadConfig, ProcessConfig
from core.processor import MangaProcessor
from gui.bridge import AsyncBridge


def _resource(relative: str) -> Path:
    if getattr(sys, "frozen", False):
        base = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    else:
        base = Path(__file__).parent.parent
    return base / relative


def _get_configs_dir() -> Path:
    system = platform.system()
    if system == "Windows":
        base = Path(os.environ.get("USERPROFILE", str(Path.home()))) / "Documents"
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

    def search(self, url: str) -> None:
        logger.info(f"Поиск: {url}")

        async def _run():
            loop = asyncio.get_running_loop()
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return await loop.run_in_executor(pool, fetch_manga_info, url)

        self._bridge.run(_run(), on_success=self._on_search_done, on_error=self._on_error)

    def download(self, params) -> None:
        logger.info(f"download() вызван, params={params}")
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception as e:
                self._send("onError", f"Ошибка параметров: {e}")
                return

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
            loop = asyncio.get_running_loop()
            with concurrent.futures.ThreadPoolExecutor() as pool:
                return await loop.run_in_executor(
                    pool,
                    lambda: download_chapters(
                        config,
                        on_progress=self._on_download_progress,
                        on_cancel=lambda: self._is_cancelled,
                    )
                )

        self._bridge.run(_run(), on_success=lambda n: self._send("onDownloadDone", n), on_error=self._on_error)

    def sort(self, params) -> None:
        logger.info(f"sort() вызван, params={params}")
        if isinstance(params, str):
            try:
                params = json.loads(params)
            except Exception as e:
                self._send("onError", f"Ошибка параметров: {e}")
                return

        base_folder = Path(params.get("folder") or get_default_folder())
        manga_name  = params.get("manga_name", "").strip()
        config_name = params.get("config_name", "")
        source_folder = base_folder / manga_name if manga_name else base_folder
        names_json = source_folder / "names.json"

        process_config = ProcessConfig(
            source_folder=source_folder,
            output_folder=source_folder,
            files_to_delete=self._load_delete_patterns(config_name),
            names_json=names_json,
        )
        processor = MangaProcessor(process_config)
        current_manga = self._current_manga

        async def _run():
            loop = asyncio.get_running_loop()
            with concurrent.futures.ThreadPoolExecutor() as pool:
                if current_manga:
                    from core.scraper import fetch_chapter_names
                    await loop.run_in_executor(
                        pool, lambda: fetch_chapter_names(current_manga.url, save_to=names_json)
                    )
                await loop.run_in_executor(
                    pool, lambda: processor.run(on_progress=self._on_sort_progress)
                )
            return True

        self._bridge.run(_run(), on_success=lambda _: self._send("onSortDone", None), on_error=self._on_error)

    def cancel(self) -> None:
        self._is_cancelled = True

    def choose_folder(self) -> None:
        paths = self._window.create_file_dialog(webview.FOLDER_DIALOG)
        if paths:
            self._send("onFolderChosen", paths[0])

    def get_configs(self) -> list[str]:
        return [f.stem for f in CONFIGS_DIR.iterdir() if f.is_file() and f.suffix == ".txt" and f.stem != "template"]

    def get_config_content(self, name: str) -> str:
        path = CONFIGS_DIR / f"{name}.txt"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def save_config(self, name: str, content: str) -> None:
        (CONFIGS_DIR / f"{name}.txt").write_text(content, encoding="utf-8")
        self._send("onConfigsSaved", self.get_configs())

    def _on_search_done(self, manga_info) -> None:
        self._current_manga = manga_info
        self._send("onSearchDone", {"name": manga_info.name, "total": manga_info.total_chapters})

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
        return [l.strip() for l in path.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]


def run_app() -> None:
    bridge = AsyncBridge()
    bridge.start()

    html_path = _resource("assets/ui.html")
    icon_path = _resource("assets/icon.ico")

    if platform.system() == "Windows":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("mangatool.app.1")

    window = webview.create_window(
        title="Manga Tool", url=str(html_path),
        width=1100, height=840, resizable=True,
        min_size=(1000, 780), background_color="#0e0d0c",
    )

    def _set_icon():
        if platform.system() != "Windows" or not icon_path.exists():
            return
        try:
            import ctypes
            hwnd = ctypes.windll.user32.GetForegroundWindow()
            h16  = ctypes.windll.user32.LoadImageW(None, str(icon_path), 1, 16,  16,  0x0010)
            h256 = ctypes.windll.user32.LoadImageW(None, str(icon_path), 1, 256, 256, 0x0010)
            if h16:  ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 0, h16)
            if h256: ctypes.windll.user32.SendMessageW(hwnd, 0x0080, 1, h256)
        except Exception as e:
            logger.warning(f"Иконка: {e}")

    window.events.shown += _set_icon

    api = MangaToolAPI(bridge=bridge, window=window)
    window.expose(api.search, api.download, api.sort, api.cancel,
                  api.choose_folder, api.get_configs, api.get_config_content, api.save_config)

    if platform.system() == "Windows":
        webview.start(gui="edgechromium", debug=False)
    elif platform.system() == "Darwin":
        webview.start(gui="cocoa", debug=False)
    else:
        webview.start(gui="gtk", debug=False)
    bridge.stop()
