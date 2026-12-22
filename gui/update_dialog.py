"""The update screen: progress, time left and storage. Jarvis keeps running behind it."""
from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QDialog, QHBoxLayout, QLabel, QProgressBar, QPushButton, QVBoxLayout

from core import evolution
from core.evolution.fetch import Fetch


def size(n: float) -> str:
    if n >= 1 << 30:
        return f"{n / (1 << 30):.1f} GB"
    if n >= 1 << 20:
        return f"{n / (1 << 20):.1f} MB"
    return f"{max(0, n) / 1024:.0f} KB"


def duration(seconds: float) -> str:
    s = int(seconds + 0.5)
    if s < 2:
        return "a moment"
    return f"{s} seconds" if s < 90 else f"{s // 60} min {s % 60:02d} s"


class UpdateDialog(QDialog):
    def __init__(self, parent=None, fetch: Fetch | None = None):
        super().__init__(parent)
        self.setWindowTitle("Update")
        self.setMinimumWidth(440)
        self.setStyleSheet(
            "QDialog{background:#070b14;} QLabel{color:#cfe9ff;font-size:13px;}"
            "QLabel#head{font-size:19px;font-weight:700;color:#4fd8ff;}"
            "QProgressBar{background:#101a2c;border:1px solid #1d3350;border-radius:7px;height:16px;"
            "text-align:center;color:white;} QProgressBar::chunk{background:#1fb6ff;border-radius:6px;}"
            "QPushButton{background:#12233b;color:#e8f6ff;border:1px solid #2b5a85;border-radius:8px;"
            "padding:7px 18px;} QPushButton:hover{background:#1a3457;}")
        box = QVBoxLayout(self)
        box.setContentsMargins(22, 20, 22, 18)
        box.setSpacing(10)
        self.head, self.bar, self.detail, self.storage = QLabel(), QProgressBar(), QLabel(), QLabel()
        self.head.setObjectName("head")
        self.bar.setRange(0, 1000)
        for label in (self.head, self.detail, self.storage):
            label.setWordWrap(True)
            label.setTextFormat(Qt.TextFormat.PlainText)
        for w in (self.head, self.bar, self.detail, self.storage):
            box.addWidget(w)
        row = QHBoxLayout()
        row.addStretch()
        self.restart = QPushButton("Restart now")
        self.close_button = QPushButton("Cancel")
        self.restart.clicked.connect(self._restart)
        self.close_button.clicked.connect(self.reject)
        row.addWidget(self.restart)
        row.addWidget(self.close_button)
        box.addLayout(row)
        self.fetch = fetch or Fetch().start()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(200)
        self.refresh()

    def refresh(self) -> None:
        f = self.fetch
        self.head.setText({"checking": "Checking for an update…", "downloading": "Downloading the update…",
                           "unpacking": "Checking the download…", "ready": "Update downloaded",
                           "current": "You're up to date", "cancelled": "Update cancelled",
                           "failed": "The update didn't download"}[f.phase])
        self.bar.setVisible(f.busy or f.phase == "ready")
        self.bar.setValue(int(f.fraction() * 1000))
        about = "" if f.exact else "about "
        if f.phase == "downloading":
            left = f.seconds_left()
            total = f" of {about}{size(f.total)}" if f.total else ""
            self.detail.setText(f"{size(f.got)}{total}\nTime left: "
                                + ("working it out…" if left is None else "about " + duration(left)))
        elif f.phase == "ready":
            text = ("It will be installed the next time Jarvis opens. Restart now, or carry on and "
                    "restart when it suits you.")
            if f.new_packages:
                text += "\nThis one also adds packages, so that start will take longer and use more space."
            self.detail.setText(text)
        elif f.phase == "failed":
            self.detail.setText(f.error)
        else:
            self.detail.setText(f.message)
        lines = []
        if f.phase == "ready":
            lines.append(f"Downloaded: {size(f.got or f.total)}")
            lines.append(f"Changes: {f.changed_files} files, {size(f.changed_bytes)}")
        if f.total and f.busy or f.phase == "ready":
            lines.append(f"Space needed while installing: {about}{size(f.needed)}")
        lines.append(f"Free on this disk: {size(f.free)}")
        self.storage.setText("\n".join(lines))
        self.restart.setVisible(f.phase == "ready" and evolution.under_launcher())
        for label in (self.detail, self.storage):        # wrapped text must never be cut off
            label.setMinimumHeight(max(0, label.heightForWidth(self.minimumWidth() - 44)))
        self.adjustSize()
        self.close_button.setText("Cancel" if f.busy else "Later" if f.phase == "ready" else "Close")
        if not f.busy:
            self.timer.stop()

    def _restart(self) -> None:
        self.restart.setEnabled(False)
        evolution.request_restart()

    def reject(self) -> None:                      # Cancel, Later, Esc and the close button
        if self.fetch.busy:
            self.fetch.cancel()
        self.timer.stop()
        super().reject()
