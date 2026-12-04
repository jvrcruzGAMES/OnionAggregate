"""Application-wide constants, version metadata, and ephemeral path helpers."""

from __future__ import annotations

import os
import socket
import sys
import tempfile
from pathlib import Path
from typing import Optional

APP_NAME = "OnionAggregate"
APP_DISPLAY_NAME = "OnionAggregate — Onion Search"
try:
    from onion_aggregate.core._build_version import APP_VERSION
except ImportError:
    APP_VERSION = "0.0.0+dev"
APP_PUBLISHER = "OnionAggregate"
GITHUB_REPO = "jvrcruzGAMES/OnionAggregate"
GITHUB_RELEASES_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"

# Never use default Tor ports (9050/9051) or Tor Browser ports (9150/9151)
PREFERRED_TOR_SOCKS_PORT_START = 19450
PREFERRED_TOR_SOCKS_PORT_END = 19550


def get_app_base_dir() -> Path:
    """Return the base directory for runtime assets (Tor binary, etc.)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent.parent


def get_bundled_resource_dir() -> Path:
    """Return PyInstaller _MEIPASS or source root for read-only bundled data."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)  # type: ignore[attr-defined]
    return Path(__file__).resolve().parent.parent.parent


def get_tor_runtime_dir() -> Path:
    """Directory where the runtime-downloaded Tor Expert Bundle is stored."""
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(local_app_data) / APP_NAME / "tor-runtime"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / APP_NAME / "tor-runtime"
    xdg_data = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(xdg_data) / APP_NAME / "tor-runtime"


def find_free_tor_port() -> int:
    """Find an available localhost TCP port outside Tor's default 9050/9051/9150/9151."""
    forbidden = {9050, 9051, 9150, 9151}
    for port in range(PREFERRED_TOR_SOCKS_PORT_START, PREFERRED_TOR_SOCKS_PORT_END):
        if port in forbidden:
            continue
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue

    # Fallback: ask OS for any ephemeral free port
    while True:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
            if port not in forbidden:
                return port


def create_ephemeral_tor_data_dir() -> Path:
    """Create a temporary directory for Tor's ephemeral runtime state."""
    return Path(tempfile.mkdtemp(prefix="oa_tor_ephemeral_"))


def get_app_icon_path() -> Optional[Path]:
    """Locate the bundled iOS-rounded PNG icon if present."""
    for base in (get_bundled_resource_dir(), get_app_base_dir()):
        candidate = base / "assets" / "icon.png"
        if candidate.is_file():
            return candidate
    return None
