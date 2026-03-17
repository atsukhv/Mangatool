# manga_tool.spec
# Сборка локально:  pyinstaller manga_tool.spec
# CI сборка:        автоматически через GitHub Actions

import sys
from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None
ROOT = Path(SPEC).parent

# ── Ресурсы внутри exe ────────────────────────────────────────────────────
datas = [
    (str(ROOT / "assets" / "ui.html"), "assets"),
    (str(ROOT / "assets" / "icon.ico"), "assets"),
]
datas += collect_data_files("webview")
datas += collect_data_files("playwright", includes=["**/*.js", "**/*.json"])
datas += collect_data_files("imageio", includes=["**/*"])

# Метаданные пакетов — нужны для importlib.metadata.version()
from PyInstaller.utils.hooks import copy_metadata
datas += copy_metadata("imageio")
datas += copy_metadata("loguru")

# ── Скрытые импорты ───────────────────────────────────────────────────────
hiddenimports = [
    "webview.platforms.winforms",
    "webview.platforms.cocoa",
    "webview.platforms.gtk",
    "webview.platforms.qt",
    "loguru",
    "imageio",
    "imageio.plugins",
    "imageio_avif",
    "playwright",
    "playwright.async_api",
    "playwright.sync_api",
    "asyncio",
    "concurrent.futures",
    "clr",           # pythonnet (нужен winforms на Windows)
]
hiddenimports += collect_submodules("webview")
hiddenimports += collect_submodules("playwright")

# ── Анализ ────────────────────────────────────────────────────────────────
a = Analysis(
    [str(ROOT / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "tkinter", "unittest", "pydoc",
        "doctest", "optparse", "ftplib", "imaplib",
        "nntplib", "poplib", "smtplib", "telnetlib", "turtle",
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="MangaTool",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,           # без консольного окна
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    onefile=True,            # ОДИН файл
    icon=str(ROOT / "assets" / "icon.ico"),
)
