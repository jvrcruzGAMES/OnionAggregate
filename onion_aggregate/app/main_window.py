"""Main PyQt6 window for OnionAggregate — Ghost Onion Search."""

from __future__ import annotations

import threading
import webbrowser
from typing import Optional

from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QAction, QColor, QFont, QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from onion_aggregate.core.config import APP_DISPLAY_NAME, APP_VERSION
from onion_aggregate.core.search_engine import (
    EngineReport,
    ResultRow,
    TorSearchClient,
    load_engines,
)
from onion_aggregate.core.tor_manager import TorManager

DARK_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #0f1117;
    color: #e6edf3;
    font-family: "Segoe UI", "Inter", sans-serif;
    font-size: 13px;
}
QLineEdit, QComboBox, QSpinBox {
    background-color: #161b22;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 7px 10px;
    color: #e6edf3;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus {
    border-color: #7c3aed;
}
QPushButton {
    background-color: #21262d;
    border: 1px solid #30363d;
    border-radius: 6px;
    padding: 7px 14px;
    color: #e6edf3;
    font-weight: 600;
}
QPushButton:hover {
    background-color: #30363d;
}
QPushButton:disabled {
    color: #6e7681;
    background-color: #161b22;
}
QPushButton#primaryBtn {
    background-color: #7c3aed;
    border-color: #8b5cf6;
    color: #ffffff;
}
QPushButton#primaryBtn:hover {
    background-color: #6d28d9;
}
QPushButton#panicBtn {
    background-color: #7f1d1d;
    border-color: #dc2626;
    color: #fecaca;
}
QPushButton#panicBtn:hover {
    background-color: #991b1b;
}
QListWidget {
    background-color: #161b22;
    border: 1px solid #30363d;
    border-radius: 8px;
    padding: 4px;
    outline: none;
}
QListWidget::item {
    border-bottom: 1px solid #21262d;
    padding: 8px;
    border-radius: 4px;
}
QListWidget::item:selected {
    background-color: #1f2430;
    border: 1px solid #7c3aed;
}
QTextBrowser {
    background-color: #161b22;
    border: 1px solid #30363d;
    border-radius: 8px;
    padding: 10px;
    color: #e6edf3;
}
QProgressBar {
    background-color: #161b22;
    border: 1px solid #30363d;
    border-radius: 4px;
    text-align: center;
    height: 14px;
    font-size: 11px;
}
QProgressBar::chunk {
    background-color: #7c3aed;
    border-radius: 3px;
}
QFrame#card {
    background-color: #161b22;
    border: 1px solid #30363d;
    border-radius: 8px;
}
"""


class TorBootstrapWorker(QThread):
    """Downloads Tor (if missing) and starts the isolated Tor subprocess."""

    progress = pyqtSignal(int, str)
    ready = pyqtSignal(int)
    failed = pyqtSignal(str)

    def __init__(self, tor_manager: TorManager, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.tor_manager = tor_manager

    def run(self) -> None:
        try:
            if not self.tor_manager.is_tor_installed():
                def _dl_cb(downloaded: int, total: int, msg: str) -> None:
                    pct = int((downloaded * 100) / total) if total > 0 else 0
                    self.progress.emit(min(pct, 99), msg)

                self.tor_manager.ensure_tor_downloaded(progress_cb=_dl_cb)

            port = self.tor_manager.start(
                bootstrap_cb=lambda pct, msg: self.progress.emit(pct, msg)
            )
            self.ready.emit(port)
        except Exception as exc:
            self.failed.emit(str(exc))


class SearchWorker(QThread):
    """Executes a parallel Ghost search over Tor in a background thread."""

    engine_updated = pyqtSignal(object)  # EngineReport
    finished_search = pyqtSignal(list, list)  # list[ResultRow], list[EngineReport]
    failed = pyqtSignal(str)

    def __init__(
        self,
        tor_socks_port: int,
        query: str,
        engines: list[dict],
        cancel_event: threading.Event,
        parent: Optional[QWidget] = None,
    ) -> None:
        super().__init__(parent)
        self.tor_socks_port = tor_socks_port
        self.query = query
        self.engines = engines
        self.cancel_event = cancel_event

    def run(self) -> None:
        try:
            client = TorSearchClient(socks_port=self.tor_socks_port)
            rows, reports = client.search(
                self.query,
                engine_ids=[str(e["id"]) for e in self.engines],
                on_engine_done=lambda rep: self.engine_updated.emit(rep),
            )
            if not self.cancel_event.is_set():
                self.finished_search.emit(rows, reports)
        except Exception as exc:
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    """Primary OnionAggregate desktop window."""

    def __init__(self, tor_manager: TorManager) -> None:
        super().__init__()
        self.tor_manager = tor_manager
        self._tor_port: Optional[int] = None
        self.engines = load_engines()
        self._all_rows: list[ResultRow] = []
        self._filtered_rows: list[ResultRow] = []
        self._engine_checks: dict[str, QCheckBox] = {}
        self._engine_badges: dict[str, QLabel] = {}
        self._bootstrap_worker: Optional[TorBootstrapWorker] = None
        self._search_worker: Optional[SearchWorker] = None
        self._cancel_event: Optional[threading.Event] = None

        self.setWindowTitle(f"{APP_DISPLAY_NAME} v{APP_VERSION}")
        self.resize(1120, 760)
        self.setStyleSheet(DARK_STYLESHEET)

        self._build_ui()
        self._bind_shortcuts()
        self._start_tor()

    def _build_ui(self) -> None:
        root = QWidget()
        self.setCentralWidget(root)
        main_layout = QVBoxLayout(root)
        main_layout.setContentsMargins(14, 14, 14, 14)
        main_layout.setSpacing(10)

        # Header bar
        header = QHBoxLayout()
        title_lbl = QLabel("Ghost Onion Search")
        title_font = QFont()
        title_font.setPointSize(15)
        title_font.setBold(True)
        title_lbl.setFont(title_font)

        self.privacy_badge = QLabel("RAM-Only • Zero Disk Writes • Tor Starting...")
        self.privacy_badge.setStyleSheet(
            "background-color: #1c2128; border: 1px solid #30363d; "
            "border-radius: 12px; padding: 4px 12px; color: #a78bfa; font-size: 12px;"
        )

        self.panic_btn = QPushButton("Panic Wipe (Ctrl+Shift+W)")
        self.panic_btn.setObjectName("panicBtn")
        self.panic_btn.clicked.connect(self.panic_wipe)

        header.addWidget(title_lbl)
        header.addStretch()
        header.addWidget(self.privacy_badge)
        header.addWidget(self.panic_btn)
        main_layout.addLayout(header)

        # Tor bootstrap progress bar
        tor_bar = QHBoxLayout()
        self.tor_status_lbl = QLabel("Initializing Tor runtime...")
        self.tor_status_lbl.setStyleSheet("color: #8b949e; font-size: 12px;")
        self.tor_progress = QProgressBar()
        self.tor_progress.setRange(0, 100)
        self.tor_progress.setValue(0)
        self.tor_progress.setFixedWidth(240)
        tor_bar.addWidget(self.tor_status_lbl, 1)
        tor_bar.addWidget(self.tor_progress)
        main_layout.addLayout(tor_bar)

        # Search input row
        search_row = QHBoxLayout()
        self.query_input = QLineEdit()
        self.query_input.setPlaceholderText("Enter onion search query (RAM-only, never saved to disk)...")
        self.query_input.setClearButtonEnabled(True)
        self.query_input.returnPressed.connect(self._on_search_clicked)

        self.search_btn = QPushButton("Search All Engines")
        self.search_btn.setObjectName("primaryBtn")
        self.search_btn.setEnabled(False)
        self.search_btn.clicked.connect(self._on_search_clicked)

        search_row.addWidget(self.query_input, 1)
        search_row.addWidget(self.search_btn)
        main_layout.addLayout(search_row)

        # Filter & sort row
        filter_row = QHBoxLayout()
        self.onion_only_chk = QCheckBox(".onion only")
        self.onion_only_chk.setChecked(True)
        self.onion_only_chk.stateChanged.connect(self._apply_filters)

        filter_row.addWidget(self.onion_only_chk)
        filter_row.addWidget(QLabel("Min engines:"))
        self.min_engines_spin = QSpinBox()
        self.min_engines_spin.setRange(1, max(1, len(self.engines)))
        self.min_engines_spin.setValue(1)
        self.min_engines_spin.valueChanged.connect(self._apply_filters)
        filter_row.addWidget(self.min_engines_spin)

        filter_row.addWidget(QLabel("Sort:"))
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["BM25 + Trust", "Engine Count"])
        self.sort_combo.currentIndexChanged.connect(self._apply_filters)
        filter_row.addWidget(self.sort_combo)

        filter_row.addStretch()
        self.result_count_lbl = QLabel("0 results")
        self.result_count_lbl.setStyleSheet("color: #8b949e;")
        filter_row.addWidget(self.result_count_lbl)
        main_layout.addLayout(filter_row)

        # Main splitter: Left (Engines) | Center (Results) | Right (Details)
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Left pane: Ghost Engines
        engines_frame = QFrame()
        engines_frame.setObjectName("card")
        eng_layout = QVBoxLayout(engines_frame)
        eng_layout.setContentsMargins(10, 10, 10, 10)
        eng_layout.setSpacing(6)

        eng_hdr = QHBoxLayout()
        eng_title = QLabel(f"Ghost Engines ({len(self.engines)})")
        eng_title.setStyleSheet("font-weight: 700; color: #c9d1d9;")
        eng_hdr.addWidget(eng_title)
        eng_hdr.addStretch()

        sel_all_btn = QPushButton("All")
        sel_all_btn.setFixedHeight(24)
        sel_all_btn.clicked.connect(lambda: self._toggle_all_engines(True))
        sel_none_btn = QPushButton("None")
        sel_none_btn.setFixedHeight(24)
        sel_none_btn.clicked.connect(lambda: self._toggle_all_engines(False))
        eng_hdr.addWidget(sel_all_btn)
        eng_hdr.addWidget(sel_none_btn)
        eng_layout.addLayout(eng_hdr)

        for eng in self.engines:
            row = QHBoxLayout()
            chk = QCheckBox(str(eng["name"]))
            chk.setChecked(True)
            badge = QLabel("idle")
            badge.setStyleSheet("color: #8b949e; font-size: 11px;")
            badge.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self._engine_checks[str(eng["id"])] = chk
            self._engine_badges[str(eng["id"])] = badge
            row.addWidget(chk, 1)
            row.addWidget(badge)
            eng_layout.addLayout(row)

        eng_layout.addStretch()
        engines_frame.setMinimumWidth(235)
        engines_frame.setMaximumWidth(280)
        splitter.addWidget(engines_frame)

        # Center pane: Results list
        self.results_list = QListWidget()
        self.results_list.currentRowChanged.connect(self._on_result_selected)
        splitter.addWidget(self.results_list)

        # Right pane: Selected result inspector + safe actions
        detail_frame = QFrame()
        detail_frame.setObjectName("card")
        detail_layout = QVBoxLayout(detail_frame)
        detail_layout.setContentsMargins(10, 10, 10, 10)
        detail_layout.setSpacing(8)

        detail_title = QLabel("Result Inspector")
        detail_title.setStyleSheet("font-weight: 700; color: #c9d1d9;")
        detail_layout.addWidget(detail_title)

        self.detail_browser = QTextBrowser()
        self.detail_browser.setOpenLinks(False)
        self.detail_browser.setPlaceholderText("Select a search result to inspect its details...")
        detail_layout.addWidget(self.detail_browser, 1)

        btn_row = QHBoxLayout()
        self.copy_url_btn = QPushButton("Copy URL")
        self.copy_url_btn.setEnabled(False)
        self.copy_url_btn.clicked.connect(self._copy_selected_url)

        self.open_url_btn = QPushButton("Open Externally")
        self.open_url_btn.setEnabled(False)
        self.open_url_btn.clicked.connect(self._open_selected_url)

        btn_row.addWidget(self.copy_url_btn)
        btn_row.addWidget(self.open_url_btn)
        detail_layout.addLayout(btn_row)

        detail_frame.setMinimumWidth(300)
        splitter.addWidget(detail_frame)
        splitter.setSizes([240, 520, 340])

        main_layout.addWidget(splitter, 1)

    def _bind_shortcuts(self) -> None:
        panic_sc = QShortcut(QKeySequence("Ctrl+Shift+W"), self)
        panic_sc.activated.connect(self.panic_wipe)

        focus_sc = QShortcut(QKeySequence("Ctrl+L"), self)
        focus_sc.activated.connect(self.query_input.setFocus)

    def _toggle_all_engines(self, checked: bool) -> None:
        for chk in self._engine_checks.values():
            chk.setChecked(checked)

    def _start_tor(self) -> None:
        self._bootstrap_worker = TorBootstrapWorker(self.tor_manager, self)
        self._bootstrap_worker.progress.connect(self._on_tor_progress)
        self._bootstrap_worker.ready.connect(self._on_tor_ready)
        self._bootstrap_worker.failed.connect(self._on_tor_failed)
        self._bootstrap_worker.start()

    def _on_tor_progress(self, pct: int, msg: str) -> None:
        self.tor_progress.setValue(pct)
        self.tor_status_lbl.setText(msg)

    def _on_tor_ready(self, port: int) -> None:
        self.tor_progress.setValue(100)
        self.tor_status_lbl.setText(f"Tor connected (isolated SOCKS5h port {port})")
        self.tor_status_lbl.setStyleSheet("color: #3fb950; font-size: 12px;")
        self.privacy_badge.setText(f"RAM-Only • Tor Port {port} • Zero Disk Writes")
        self._tor_port = port
        self.search_btn.setEnabled(True)

    def _on_tor_failed(self, err: str) -> None:
        self.tor_status_lbl.setText(f"Tor error: {err}")
        self.tor_status_lbl.setStyleSheet("color: #f85149; font-size: 12px;")
        QMessageBox.critical(
            self,
            "Tor Initialization Failed",
            f"Could not download or start Tor:\n\n{err}",
        )

    def _on_search_clicked(self) -> None:
        if self._tor_port is None:
            return
        query = self.query_input.text().strip()
        if not query:
            return
        if self._search_worker and self._search_worker.isRunning():
            return

        selected_ids = {eid for eid, chk in self._engine_checks.items() if chk.isChecked()}
        selected_engines = [e for e in self.engines if str(e["id"]) in selected_ids]
        if not selected_engines:
            QMessageBox.information(self, "No Engines Selected", "Select at least one search engine.")
            return

        self.search_btn.setEnabled(False)
        self.search_btn.setText("Searching...")
        self.results_list.clear()
        self.detail_browser.clear()
        self.copy_url_btn.setEnabled(False)
        self.open_url_btn.setEnabled(False)
        self._all_rows = []
        self._filtered_rows = []
        self.result_count_lbl.setText("Searching via isolated Tor circuits...")

        for eid, badge in self._engine_badges.items():
            if eid in selected_ids:
                badge.setText("pending...")
                badge.setStyleSheet("color: #d29922; font-size: 11px;")
            else:
                badge.setText("skipped")
                badge.setStyleSheet("color: #6e7681; font-size: 11px;")

        self._cancel_event = threading.Event()
        self._search_worker = SearchWorker(
            self._tor_port, query, selected_engines, self._cancel_event, self
        )
        self._search_worker.engine_updated.connect(self._on_engine_updated)
        self._search_worker.finished_search.connect(self._on_search_finished)
        self._search_worker.failed.connect(self._on_search_failed)
        self._search_worker.start()

    def _on_engine_updated(self, report: EngineReport) -> None:
        badge = self._engine_badges.get(report.engine_id)
        if not badge:
            return
        if report.status == "ok":
            badge.setText(f"{report.count} ({report.elapsed_ms / 1000:.1f}s)")
            badge.setStyleSheet("color: #3fb950; font-size: 11px;")
        elif report.status == "empty":
            badge.setText(f"0 ({report.elapsed_ms / 1000:.1f}s)")
            badge.setStyleSheet("color: #8b949e; font-size: 11px;")
        elif report.status == "captcha":
            badge.setText("captcha")
            badge.setStyleSheet("color: #d29922; font-size: 11px;")
        else:
            badge.setText("error")
            badge.setToolTip(report.error)
            badge.setStyleSheet("color: #f85149; font-size: 11px;")

    def _on_search_finished(self, rows: list[ResultRow], _reports: list[EngineReport]) -> None:
        self.search_btn.setEnabled(True)
        self.search_btn.setText("Search All Engines")
        self._all_rows = rows
        self._apply_filters()

    def _on_search_failed(self, err: str) -> None:
        self.search_btn.setEnabled(True)
        self.search_btn.setText("Search All Engines")
        self.result_count_lbl.setText(f"Search failed: {err}")

    def _apply_filters(self) -> None:
        onion_only = self.onion_only_chk.isChecked()
        min_eng = self.min_engines_spin.value()
        sort_by_engines = self.sort_combo.currentIndex() == 1

        filtered = [
            r
            for r in self._all_rows
            if (not onion_only or r.onion) and len(r.engines) >= min_eng
        ]
        if sort_by_engines:
            filtered.sort(key=lambda r: (len(r.engines), r.final_score), reverse=True)
        else:
            filtered.sort(key=lambda r: (r.final_score, len(r.engines)), reverse=True)

        self._filtered_rows = filtered
        self.results_list.clear()
        for row in filtered:
            eng_str = ", ".join(row.engines)
            flag_str = f"  [⚠ {row.scam_flag}]" if row.scam_flag else ""
            text = (
                f"{row.title}{flag_str}\n"
                f"{row.url}\n"
                f"Engines ({len(row.engines)}): {eng_str}  |  Score: {row.final_score:.2f}"
            )
            item = QListWidgetItem(text)
            if row.scam_flag:
                item.setForeground(QColor("#f0883e"))
            self.results_list.addItem(item)

        self.result_count_lbl.setText(f"{len(filtered)} results (RAM-only)")

    def _on_result_selected(self, index: int) -> None:
        if index < 0 or index >= len(self._filtered_rows):
            self.detail_browser.clear()
            self.copy_url_btn.setEnabled(False)
            self.open_url_btn.setEnabled(False)
            return

        row = self._filtered_rows[index]
        self.copy_url_btn.setEnabled(True)
        self.open_url_btn.setEnabled(True)

        scam_html = (
            f"<p style='color:#f0883e;'><b>Warning:</b> {row.scam_flag}</p>"
            if row.scam_flag
            else ""
        )
        engines_html = ", ".join(row.engines)
        self.detail_browser.setHtml(
            f"<h3>{self._esc(row.title)}</h3>"
            f"<p><code style='color:#a78bfa;'>{self._esc(row.url)}</code></p>"
            f"{scam_html}"
            f"<p>{self._esc(row.snippet or 'No snippet available.')}</p>"
            f"<hr>"
            f"<p style='color:#8b949e;font-size:12px;'>"
            f"<b>Engines ({len(row.engines)}):</b> {self._esc(engines_html)}<br>"
            f"<b>BM25:</b> {row.bm25_score:.3f} &nbsp;|&nbsp; "
            f"<b>Trust:</b> {row.trust_score:.1f} &nbsp;|&nbsp; "
            f"<b>Final Score:</b> {row.final_score:.3f}</p>"
        )

    @staticmethod
    def _esc(s: str) -> str:
        return (
            s.replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
        )

    def _copy_selected_url(self) -> None:
        idx = self.results_list.currentRow()
        if 0 <= idx < len(self._filtered_rows):
            QApplication.clipboard().setText(self._filtered_rows[idx].url)

    def _open_selected_url(self) -> None:
        idx = self.results_list.currentRow()
        if not (0 <= idx < len(self._filtered_rows)):
            return
        url = self._filtered_rows[idx].url
        reply = QMessageBox.warning(
            self,
            "External Browser Warning",
            "Opening an .onion link in your default OS browser may fail or leak DNS "
            "if your default browser is not Tor Browser.\n\n"
            f"Open externally?\n{url}",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            webbrowser.open(url)

    def panic_wipe(self) -> None:
        """Atomically purge all in-memory queries, results, and clipboard."""
        self.query_input.clear()
        self._all_rows.clear()
        self._filtered_rows.clear()
        self.results_list.clear()
        self.detail_browser.clear()
        self.copy_url_btn.setEnabled(False)
        self.open_url_btn.setEnabled(False)
        self.result_count_lbl.setText("0 results (wiped)")
        for badge in self._engine_badges.values():
            badge.setText("idle")
            badge.setStyleSheet("color: #8b949e; font-size: 11px;")
        QApplication.clipboard().clear()

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self.panic_wipe()
        self.tor_manager.stop()
        super().closeEvent(event)
