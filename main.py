"""
main.py - tochka vhoda.

V frozen exe Playwright ischet Chromium cherez PLAYWRIGHT_BROWSERS_PATH.
Inno Setup propisyvaet etu peremennuyu v reestr pri ustanovke.
Pri obychnom zapuske (python main.py) - ischet sistemnyy Playwright.
"""
import sys
import os
from pathlib import Path


def _setup_playwright_path() -> None:
    """
    В frozen exe указываем Playwright где искать Chromium —
    в папке рядом с exe: {app}/chromium/
    Inno Setup уже прописал это в реестр, но env может не подхватиться
    до перезапуска — страхуемся явной установкой.
    """
    if not getattr(sys, "frozen", False):
        return
    exe_dir = Path(sys.executable).parent
    chromium_dir = exe_dir / "chromium"
    if chromium_dir.exists():
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(chromium_dir)


def _install_browser() -> None:
    """Вызывается с флагом --install-browser (оставлен для совместимости)."""
    import subprocess
    result = subprocess.run(
        [sys.executable, "-m", "playwright", "install", "chromium"],
        capture_output=False,
    )
    sys.exit(result.returncode)


def _uninstall_browser() -> None:
    """Вызывается при удалении приложения."""
    import subprocess
    subprocess.run(
        [sys.executable, "-m", "playwright", "uninstall", "chromium"],
        capture_output=False,
    )
    sys.exit(0)


if __name__ == "__main__":
    if "--install-browser" in sys.argv:
        _install_browser()
    elif "--uninstall-browser" in sys.argv:
        _uninstall_browser()
    else:
        _setup_playwright_path()
        from gui.app import run_app
        run_app()