"""PyQt6 Wizard UI for installing, updating, and uninstalling OnionAggregate."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Optional

from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from onion_aggregate.app.main_window import DARK_STYLESHEET
from onion_aggregate.core.config import APP_DISPLAY_NAME, APP_NAME, APP_VERSION
from onion_aggregate.installer.installer_core import (
    MAIN_EXE_NAME,
    detect_macos_app_bundle,
    get_default_install_dir,
    get_installed_info,
    install_or_update,
    uninstall_app,
    update_from_github_release,
)


class _ActionWorker(QThread):
    progress = pyqtSignal(int, str)
    done = pyqtSignal(bool, str, str)  # success, message, launched_exe

    def __init__(
        self,
        mode: str,
        install_dir: Path,
        desktop_shortcut: bool,
        start_menu_shortcut: bool,
        remove_tor: bool,
    ) -> None:
        super().__init__()
        self.mode = mode
        self.install_dir = install_dir
        self.desktop_shortcut = desktop_shortcut
        self.start_menu_shortcut = start_menu_shortcut
        self.remove_tor = remove_tor

    def run(self) -> None:
        try:
            if self.mode in ("install", "update"):
                exe = install_or_update(
                    install_dir=self.install_dir,
                    desktop_shortcut=self.desktop_shortcut,
                    start_menu_shortcut=self.start_menu_shortcut,
                    progress_cb=lambda pct, msg: self.progress.emit(pct, msg),
                )
                self.done.emit(True, f"{APP_NAME} v{APP_VERSION} is ready.", str(exe))
            elif self.mode == "github_update":
                new_ver = update_from_github_release(
                    install_dir=self.install_dir,
                    progress_cb=lambda pct, msg: self.progress.emit(pct, msg),
                )
                target = (
                    (detect_macos_app_bundle() / "Contents" / "MacOS" / MAIN_EXE_NAME)
                    if sys.platform == "darwin" and detect_macos_app_bundle() is not None
                    else (self.install_dir / MAIN_EXE_NAME)
                )
                self.done.emit(
                    True,
                    f"Updated {APP_NAME} to v{new_ver} from GitHub Releases.",
                    str(target),
                )
            elif self.mode == "uninstall":
                uninstall_app(
                    install_dir=self.install_dir,
                    remove_tor_runtime=self.remove_tor,
                    progress_cb=lambda pct, msg: self.progress.emit(pct, msg),
                )
                self.done.emit(True, f"{APP_NAME} has been uninstalled.", "")
        except Exception as exc:
            self.done.emit(False, str(exc), "")


class InstallerWindow(QMainWindow):
    """PyQt6 Installer / Updater / Uninstaller window."""

    def __init__(self, uninstall_mode: bool = False, initial_dir: Optional[Path] = None) -> None:
        super().__init__()
        self._uninstall_requested = uninstall_mode
        self._worker: Optional[_ActionWorker] = None
        self._installed_exe: Optional[Path] = None

        self.setWindowTitle(f"{APP_NAME} Setup — v{APP_VERSION}")
        self.resize(580, 420)
        self.setStyleSheet(DARK_STYLESHEET)

        default_dir = initial_dir or get_default_install_dir()
        self._build_ui(default_dir)
        self._refresh_state()

    def _build_ui(self, default_dir: Path) -> None:
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(12)

        title = QLabel(f"{APP_DISPLAY_NAME}")
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #f0f6fc;")
        root.addWidget(title)

        self.subtitle_lbl = QLabel(f"Installer, Updater & Uninstaller • Version {APP_VERSION}")
        self.subtitle_lbl.setStyleSheet("color: #8b949e; font-size: 12px;")
        root.addWidget(self.subtitle_lbl)

        self.state_banner = QLabel("")
        self.state_banner.setWordWrap(True)
        self.state_banner.setStyleSheet(
            "background: #161b22; border: 1px solid #30363d; border-radius: 6px; padding: 10px;"
        )
        root.addWidget(self.state_banner)

        # Install directory picker
        dir_row = QHBoxLayout()
        dir_row.addWidget(QLabel("Install folder:"))
        self.dir_input = QLineEdit(str(default_dir))
        self.dir_input.textChanged.connect(lambda _t: self._refresh_state())
        dir_row.addWidget(self.dir_input, 1)
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self._browse_dir)
        dir_row.addWidget(browse_btn)
        root.addLayout(dir_row)

        # Options card
        opts_frame = QFrame()
        opts_frame.setStyleSheet("background: #161b22; border: 1px solid #21262d; border-radius: 6px;")
        opts_layout = QVBoxLayout(opts_frame)
        opts_layout.setContentsMargins(12, 10, 12, 10)
        opts_layout.setSpacing(6)

        self.desktop_cb = QCheckBox("Create Desktop shortcut")
        self.desktop_cb.setChecked(True)
        opts_layout.addWidget(self.desktop_cb)

        self.start_menu_cb = QCheckBox("Create Start Menu / App Launcher shortcut")
        self.start_menu_cb.setChecked(True)
        opts_layout.addWidget(self.start_menu_cb)

        self.remove_tor_cb = QCheckBox("Also remove downloaded Tor runtime on uninstall")
        self.remove_tor_cb.setChecked(True)
        opts_layout.addWidget(self.remove_tor_cb)
        root.addWidget(opts_frame)

        # Progress
        self.status_lbl = QLabel("Ready.")
        self.status_lbl.setStyleSheet("font-size: 12px; color: #8b949e;")
        root.addWidget(self.status_lbl)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        root.addWidget(self.progress_bar)

        root.addStretch(1)

        # Action buttons
        btn_row = QHBoxLayout()
        self.install_btn = QPushButton("Install")
        self.install_btn.setObjectName("primaryBtn")
        self.install_btn.clicked.connect(lambda: self._start_action("install"))
        btn_row.addWidget(self.install_btn)

        self.update_btn = QPushButton("Update / Repair")
        self.update_btn.setObjectName("primaryBtn")
        self.update_btn.clicked.connect(lambda: self._start_action("update"))
        btn_row.addWidget(self.update_btn)

        self.github_update_btn = QPushButton("Update from GitHub")
        self.github_update_btn.clicked.connect(lambda: self._start_action("github_update"))
        btn_row.addWidget(self.github_update_btn)

        self.uninstall_btn = QPushButton("Uninstall")
        self.uninstall_btn.setObjectName("panicBtn")
        self.uninstall_btn.clicked.connect(lambda: self._start_action("uninstall"))
        btn_row.addWidget(self.uninstall_btn)

        btn_row.addStretch(1)

        self.launch_btn = QPushButton(f"Launch {APP_NAME}")
        self.launch_btn.setVisible(False)
        self.launch_btn.clicked.connect(self._launch_app)
        btn_row.addWidget(self.launch_btn)

        close_btn = QPushButton("Close")
        close_btn.clicked.connect(self.close)
        btn_row.addWidget(close_btn)
        root.addLayout(btn_row)

    def _browse_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, "Select Installation Directory", self.dir_input.text()
        )
        if chosen:
            self.dir_input.setText(chosen)

    def _refresh_state(self) -> None:
        macos_bundle = detect_macos_app_bundle()
        if sys.platform == "darwin" and macos_bundle is not None:
            self.state_banner.setText(
                f"macOS App Bundle: {macos_bundle}\n"
                f"Current version: v{APP_VERSION}"
            )
            self.install_btn.setVisible(False)
            self.update_btn.setVisible(False)
            self.github_update_btn.setVisible(True)
            self.uninstall_btn.setVisible(True)
            self.remove_tor_cb.setVisible(True)
            self.desktop_cb.setVisible(False)
            self.start_menu_cb.setVisible(False)
            return

        install_dir = Path(self.dir_input.text().strip() or str(get_default_install_dir()))
        info = get_installed_info(install_dir)
        if info is not None:
            self.state_banner.setText(
                f"Detected existing installation: v{info.version} at {info.install_dir}\n"
                f"Bundled version: v{APP_VERSION}"
            )
            self.install_btn.setVisible(False)
            self.update_btn.setVisible(True)
            self.github_update_btn.setVisible(True)
            self.uninstall_btn.setVisible(True)
            self.remove_tor_cb.setVisible(True)
            if self._uninstall_requested:
                self.status_lbl.setText("Uninstall mode selected.")
        else:
            self.state_banner.setText(
                f"{APP_NAME} is not currently installed in this folder.\n"
                f"Click Install to deploy v{APP_VERSION}."
            )
            self.install_btn.setVisible(True)
            self.update_btn.setVisible(False)
            self.github_update_btn.setVisible(False)
            self.uninstall_btn.setVisible(False)
            self.remove_tor_cb.setVisible(False)

    def _start_action(self, mode: str) -> None:
        install_dir = Path(self.dir_input.text().strip())
        if mode == "uninstall":
            confirm = QMessageBox.question(
                self,
                f"Uninstall {APP_NAME}",
                f"Remove {APP_NAME} from:\n{install_dir}?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if confirm != QMessageBox.StandardButton.Yes:
                return

        self.install_btn.setEnabled(False)
        self.update_btn.setEnabled(False)
        self.github_update_btn.setEnabled(False)
        self.uninstall_btn.setEnabled(False)
        self.launch_btn.setVisible(False)
        self.progress_bar.setValue(0)

        self._worker = _ActionWorker(
            mode=mode,
            install_dir=install_dir,
            desktop_shortcut=self.desktop_cb.isChecked(),
            start_menu_shortcut=self.start_menu_cb.isChecked(),
            remove_tor=self.remove_tor_cb.isChecked(),
        )
        self._worker.progress.connect(self._on_progress)
        self._worker.done.connect(self._on_done)
        self._worker.start()

    def _on_progress(self, pct: int, msg: str) -> None:
        self.progress_bar.setValue(pct)
        self.status_lbl.setText(msg)

    def _on_done(self, ok: bool, msg: str, exe_path: str) -> None:
        self.install_btn.setEnabled(True)
        self.update_btn.setEnabled(True)
        self.github_update_btn.setEnabled(True)
        self.uninstall_btn.setEnabled(True)

        if ok:
            self.progress_bar.setValue(100)
            self.status_lbl.setText(msg)
            self.status_lbl.setStyleSheet("font-size: 12px; color: #3fb950;")
            if exe_path:
                self._installed_exe = Path(exe_path)
                self.launch_btn.setVisible(True)
            self._refresh_state()
        else:
            self.status_lbl.setText(f"Error: {msg}")
            self.status_lbl.setStyleSheet("font-size: 12px; color: #f85149;")
            QMessageBox.critical(self, "Operation Failed", msg)

    def _launch_app(self) -> None:
        if self._installed_exe and self._installed_exe.is_file():
            kwargs: dict = {}
            if sys.platform == "win32":
                kwargs["creationflags"] = subprocess.DETACHED_PROCESS
            subprocess.Popen([str(self._installed_exe)], **kwargs)
            self.close()
