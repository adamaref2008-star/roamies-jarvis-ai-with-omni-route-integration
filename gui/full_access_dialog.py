"""The warning the owner reads and accepts before full access is on."""
from __future__ import annotations

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout

from core import fullaccess

WARNING = (
    "With full access, the assistant can run any command on this PC without asking first: read, change "
    "and delete your files, install programs and change settings.\n\n"
    "It can mishear you, make mistakes, or be tricked by text in a web page, email or file it reads. "
    "Deleted files may be gone for good, and private files could be sent somewhere. Anyone who can talk "
    "to it, or uses your paired phone, gets the same power.\n\n"
    "Back up anything important first. You can turn this off at any time by saying \"turn off full "
    "access\".\n\nTo accept this, type FULL ACCESS below.")


class FullAccessDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Full access")
        self.setMinimumSize(480, 390)
        self.setStyleSheet(
            "QDialog{background:#120a0e;} QLabel{color:#ffe3e3;font-size:13px;}"
            "QLineEdit{background:#22121a;color:white;border:1px solid #a33;border-radius:7px;padding:7px;}"
            "QPushButton{background:#3a1620;color:white;border:1px solid #a33;border-radius:8px;"
            "padding:7px 18px;} QPushButton:disabled{color:#777;border-color:#444;}")
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 20, 22, 18)
        text = QLabel(WARNING)
        text.setWordWrap(True)
        text.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(text, 1)
        self.typed = QLineEdit()
        self.typed.setPlaceholderText(fullaccess.PHRASE)
        box.addWidget(self.typed)
        row = QHBoxLayout()
        off = QPushButton("Turn it off" if fullaccess.enabled() else "Cancel")
        off.clicked.connect(self._off)
        self.on = QPushButton("Turn on full access")
        self.on.setEnabled(False)
        self.on.setAutoDefault(False)
        off.setDefault(True)
        self.on.clicked.connect(self._on)
        self.typed.textChanged.connect(lambda t: self.on.setEnabled(t.strip().upper() == fullaccess.PHRASE))
        row.addStretch()
        row.addWidget(off)
        row.addWidget(self.on)
        box.addLayout(row)

    def _on(self) -> None:
        if fullaccess.set_enabled(True, self.typed.text()):
            self.accept()

    def _off(self) -> None:
        if fullaccess.enabled():
            fullaccess.set_enabled(False)
            fullaccess.stop_all()
        self.reject()
