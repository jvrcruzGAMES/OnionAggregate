"""Platform-aware build script for OnionAggregate PyInstaller bundles."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run_pyinstaller(spec_name: str) -> None:
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(ROOT / spec_name)]
    print(f"==> Running: {' '.join(cmd)}")
    subprocess.run(cmd, check=True, cwd=str(ROOT))


def main() -> int:
    if sys.platform == "win32":
        run_pyinstaller("onion_aggregate.spec")
        run_pyinstaller("onion_aggregate_setup.spec")
    elif sys.platform == "darwin":
        # Build child updater first, then bundle inside OnionAggregate.app/Contents/MacOS/
        run_pyinstaller("onion_aggregate_setup.spec")
        run_pyinstaller("onion_aggregate.spec")
        updater_bin = ROOT / "dist" / "OnionAggregate-Updater"
        app_macos_dir = ROOT / "dist" / "OnionAggregate.app" / "Contents" / "MacOS"
        if updater_bin.is_file() and app_macos_dir.is_dir():
            target = app_macos_dir / "OnionAggregate-Updater"
            shutil.copy2(updater_bin, target)
            os.chmod(target, 0o755)
            print(f"Embedded child updater inside bundle: {target}")
    else:
        # Linux: build main binary only (no updater); package with packaging/linux/build_appimage.sh
        run_pyinstaller("onion_aggregate.spec")

    print("\nBuild complete. Output in:", ROOT / "dist")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
