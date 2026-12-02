"""Entry point for the Main OnionAggregate PyQt6 application."""

from __future__ import annotations

import atexit
import signal
import sys

from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication

from onion_aggregate.app.main_window import MainWindow
from onion_aggregate.core.config import APP_DISPLAY_NAME, APP_NAME, get_app_icon_path
from onion_aggregate.core.tor_manager import TorManager


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_DISPLAY_NAME)
    icon_path = get_app_icon_path()
    if icon_path is not None:
        app.setWindowIcon(QIcon(str(icon_path)))

    tor_manager = TorManager()
    atexit.register(tor_manager.stop)
    app.aboutToQuit.connect(tor_manager.stop)

    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(sig, lambda *_args: tor_manager.stop())
        except Exception:
            pass

    window = MainWindow(tor_manager=tor_manager)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
