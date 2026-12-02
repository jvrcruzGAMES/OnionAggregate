# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for OnionAggregate-Setup (Windows) and OnionAggregate-Updater (macOS child)."""

import sys
from pathlib import Path

ROOT = Path(SPECPATH)

if sys.platform.startswith("linux"):
    raise RuntimeError("Linux builds must use AppImage with embedded update info (no separate updater).")

if sys.platform == "win32":
    MAIN_BIN = "OnionAggregate.exe"
    PAYLOAD_PATH = ROOT / "dist" / MAIN_BIN
    if not PAYLOAD_PATH.is_file():
        raise FileNotFoundError(
            f"Main app binary not found at {PAYLOAD_PATH}. Build onion_aggregate.spec first."
        )
    DATAS = [
        (str(PAYLOAD_PATH), "payload"),
        (str(ROOT / "assets" / "icon.png"), "assets"),
    ]
    EXE_NAME = "OnionAggregate-Setup"
    ICON_PATH = str(ROOT / "assets" / "icon.ico")
else:
    # macOS: built as a child program inside OnionAggregate.app/Contents/MacOS/
    DATAS = [
        (str(ROOT / "assets" / "icon.png"), "assets"),
    ]
    EXE_NAME = "OnionAggregate-Updater"
    ICON_PATH = str(ROOT / "assets" / "icon.icns")

a = Analysis(
    [str(ROOT / "onion_aggregate" / "installer" / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=DATAS,
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "bs4", "socks"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=EXE_NAME,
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
