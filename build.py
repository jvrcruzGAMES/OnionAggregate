"""Build both PyInstaller applications: OnionAggregate and OnionAggregate-Setup."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run_spec(spec_file: str) -> None:
    cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(ROOT / spec_file)]
    print(f"Building {spec_file}...")
    subprocess.run(cmd, check=True, cwd=str(ROOT))


def main() -> int:
    run_spec("onion_aggregate.spec")
    run_spec("onion_aggregate_setup.spec")
    print("Done. Executables created in:", ROOT / "dist")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
