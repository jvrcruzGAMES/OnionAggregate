"""Shared dark Qt stylesheet for OnionAggregate and OnionAggregate-Setup."""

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
