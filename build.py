"""Platform-aware build script for OnionAggregate PyInstaller bundles."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from onion_aggregate.core.config import APP_NAME

ROOT = Path(__file__).resolve().parent
JPA_BUNDLE_ID = "games.jvrcruz.onionaggregate"
VERSION_MODULE = ROOT / "onion_aggregate" / "core" / "_build_version.py"


def parse_version(value: str) -> str:
    version = value.removeprefix("v")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:[-+][0-9A-Za-z.-]+)?", version):
        raise argparse.ArgumentTypeError("version must be like 1.2.3 or v1.2.3")
    return version


def write_build_version(version: str, path: Path = VERSION_MODULE) -> None:
    path.write_text(f"APP_VERSION = {version!r}\n", encoding="utf-8")


def run_pyinstaller(spec_name: str) -> None:
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(ROOT / spec_name)]
    print(f"==> Running: {' '.join(cmd)}")
    subprocess.run(cmd, check=True, cwd=str(ROOT))


def create_jpa_package(exe_path: Path, icon_path: Path, output_path: Path, version: str) -> None:
    """Package the standalone Windows app for JPA Store, without the setup program."""
    for path in (exe_path, icon_path):
        if not path.is_file():
            raise FileNotFoundError(path)

    manifest = {
        "bundleId": JPA_BUNDLE_ID,
        "name": APP_NAME,
        "version": version,
        "icon": "assets/icon.png",
        "entryPoint": f"root/{exe_path.name}",
        "shortcut": {"create": True, "target": f"root/{exe_path.name}"},
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output_path, "w", compression=zipfile.ZIP_DEFLATED) as package:
        package.writestr("manifest.json", json.dumps(manifest, indent=2) + "\n")
        package.write(exe_path, f"root/{exe_path.name}")
        package.write(icon_path, "assets/icon.png")
    print(f"==> Created JPA Store package: {output_path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build OnionAggregate release artifacts")
    parser.add_argument("--version", required=True, type=parse_version)
    args = parser.parse_args(argv)
    write_build_version(args.version)

    if sys.platform == "win32":
        run_pyinstaller("onion_aggregate.spec")
        run_pyinstaller("onion_aggregate_setup.spec")
        create_jpa_package(
            ROOT / "dist" / "OnionAggregate.exe",
            ROOT / "assets" / "icon.png",
            ROOT / "dist" / "OnionAggregate.jpa",
            args.version,
        )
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
