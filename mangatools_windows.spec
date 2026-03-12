# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_all

imageio_datas, imageio_bins, imageio_hidden = collect_all("imageio")
play_datas, play_bins, play_hidden = collect_all("playwright")

datas = imageio_datas + play_datas + [
    ("assets/ui.html", "assets"),
]

binaries = imageio_bins + play_bins
hiddenimports = imageio_hidden + play_hidden

a = Analysis(
    ['main.py'],
    pathex=[],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    excludes=["PyQt6"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="mangatools",
    console=False,
    upx=True,
)