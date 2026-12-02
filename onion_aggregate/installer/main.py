"""Entry point for the OnionAggregate Installer / Updater / Uninstaller PyQt6 app."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from onion_aggregate.core.config import APP_NAME, get_app_icon_path
from onion_aggregate.installer.installer_window import InstallerWindow


def main() -> int:
    parser = argparse.ArgumentParser(description=f"{APP_NAME} Installer / Updater / Uninstaller")
    parser.add_argument("--uninstall", action="store_true", help="Open directly in uninstall mode")
    parser.add_argument("--install-dir", type=str, default="", help="Initial installation directory")
    args, qt_args = parser.parse_known_args()

    app = QApplication([sys.argv[0], *qt_args])
    app.setApplicationName(f"{APP_NAME} Setup")
    icon_path = get_app_icon_path()
    if icon_path is not None:
        app.setWindowIcon(QIcon(str(icon_path)))

    initial_dir = Path(args.install_dir) if args.install_dir else None
    window = InstallerWindow(uninstall_mode=args.uninstall, initial_dir=initial_dir)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
