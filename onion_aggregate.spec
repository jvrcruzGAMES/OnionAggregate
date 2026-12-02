# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the main OnionAggregate PyQt6 application."""

import sys
from pathlib import Path

ROOT = Path(SPECPATH)

if sys.platform == "win32":
    ICON_PATH = str(ROOT / "assets" / "icon.ico")
elif sys.platform == "darwin":
    ICON_PATH = str(ROOT / "assets" / "icon.icns")
else:
    ICON_PATH = str(ROOT / "assets" / "icon.png")

a = Analysis(
    [str(ROOT / "onion_aggregate" / "app" / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(ROOT / "onion_aggregate" / "core" / "engines.json"), "onion_aggregate/core"),
        (str(ROOT / "assets" / "icon.png"), "assets"),
    ],
    hiddenimports=["socks", "socksocket", "bs4"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="OnionAggregate",
    icon=ICON_PATH,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

if sys.platform == "darwin":
    app = BUNDLE(
        exe,
        name="OnionAggregate.app",
        icon=ICON_PATH,
        bundle_identifier="org.onionaggregate.app",
    )
