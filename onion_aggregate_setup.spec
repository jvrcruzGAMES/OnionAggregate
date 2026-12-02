# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for the OnionAggregate Installer / Updater / Uninstaller PyQt6 app."""

import sys
from pathlib import Path

ROOT = Path(SPECPATH)
MAIN_BIN = "OnionAggregate.exe" if sys.platform == "win32" else "OnionAggregate"
PAYLOAD_PATH = ROOT / "dist" / MAIN_BIN

if not PAYLOAD_PATH.is_file():
    raise FileNotFoundError(
        f"Main app binary not found at {PAYLOAD_PATH}. Build onion_aggregate.spec first."
    )

a = Analysis(
    [str(ROOT / "onion_aggregate" / "installer" / "main.py")],
    pathex=[str(ROOT)],
    binaries=[],
    datas=[
        (str(PAYLOAD_PATH), "payload"),
    ],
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
    name="OnionAggregate-Setup",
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
