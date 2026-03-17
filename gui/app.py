"""
gui/app.py
Главное окно приложения на базе pywebview.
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
    """
    Возвращает путь к ресурсу.
    В обычном режиме — относительно корня проекта.
    В PyInstaller frozen exe — из временной папки _MEIPASS.
    """
    if getattr(sys, "frozen", False):
        base = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    else:
        base = Path(__file__).parent.parent
    return base / relative


def _get_configs_dir() -> Path:
    """
    Папка с конфигами в Документах пользователя.
    Windows : ~/Documents/MangaToolConfigs
    macOS   : ~/Documents/MangaToolConfigs
    Linux   : ~/Documents/MangaToolConfigs (или ~/ если Documents нет)
    """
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
        self._bridge.run(
            fetch_manga_info(url),
            on_success=self._on_search_done,
            on_error=self._on_error,
        )

    def download(self, params) -> None:
        logger.info(f"download() вызван, params type={type(params)}, value={params}")

        # pywebview может передать params как строку JSON — парсим
        if isinstance(params, str):
            import json as _json
            try:
                params = _json.loads(params)
            except Exception as e:
                logger.error(f"Не удалось распарсить params: {e}")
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

    def sort(self, params) -> None:
        logger.info(f"sort() вызван, params type={type(params)}, value={params}")

        if isinstance(params, str):
            import json as _json
            try:
                params = _json.loads(params)
            except Exception as e:
                logger.error(f"Не удалось распарсить params: {e}")
                self._send("onError", f"Ошибка параметров: {e}")
                return

        base_folder = Path(params.get("folder") or get_default_folder())
        manga_name  = params.get("manga_name", "").strip()
        config_name = params.get("config_name", "")
        files_to_delete = self._load_delete_patterns(config_name)

        source_folder = base_folder / manga_name if manga_name else base_folder
        logger.info(f"Сортировка из: {source_folder}")

        names_json = source_folder / "names.json"

        process_config = ProcessConfig(
            source_folder=source_folder,
            output_folder=source_folder,
            files_to_delete=files_to_delete,
            names_json=names_json,
        )
        processor = MangaProcessor(process_config)

        async def _run():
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
        return [
            f.stem for f in CONFIGS_DIR.iterdir()
            if f.is_file() and f.suffix == ".txt" and f.stem != "template"
        ]

    def get_config_content(self, name: str) -> str:
        path = CONFIGS_DIR / f"{name}.txt"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def save_config(self, name: str, content: str) -> None:
        (CONFIGS_DIR / f"{name}.txt").write_text(content, encoding="utf-8")
        logger.info(f"Конфиг сохранён: {CONFIGS_DIR / name}.txt")
        self._send("onConfigsSaved", self.get_configs())

    # ── Callbacks ─────────────────────────────────────────────────────────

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

    html_path = _resource("assets/ui.html")
    if not html_path.exists():
        raise FileNotFoundError(f"Не найден UI: {html_path}")

    icon_path = _resource("assets/icon.ico")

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

    # AppUserModelID — без этого Windows не показывает иконку в панели задач
    if platform.system() == "Windows":
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("mangatool.app.1")

    def _set_icon():
        if platform.system() != "Windows" or not icon_path.exists():
            return
        try:
            import ctypes
            ICON_SMALL, ICON_BIG = 0, 1
            WM_SETICON      = 0x0080
            IMAGE_ICON      = 1
            LR_LOADFROMFILE = 0x0010
            hwnd = ctypes.windll.user32.GetForegroundWindow()
            h16  = ctypes.windll.user32.LoadImageW(None, str(icon_path), IMAGE_ICON, 16,  16,  LR_LOADFROMFILE)
            h256 = ctypes.windll.user32.LoadImageW(None, str(icon_path), IMAGE_ICON, 256, 256, LR_LOADFROMFILE)
            if h16:  ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_SMALL, h16)
            if h256: ctypes.windll.user32.SendMessageW(hwnd, WM_SETICON, ICON_BIG,   h256)
            logger.debug("Иконка установлена через WinAPI")
        except Exception as e:
            logger.warning(f"Не удалось установить иконку: {e}")

    # events.shown — окно гарантированно существует
    window.events.shown += _set_icon

    if platform.system() == "Windows":
        webview.start(gui="edgechromium", debug=False)
    elif platform.system() == "Darwin":
        webview.start(gui="cocoa", debug=False)
    else:
        webview.start(gui="gtk", debug=False)
    bridge.stop()