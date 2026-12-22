"""The Stop button that is on screen whenever Game Pilot is playing, however it was started."""
from __future__ import annotations

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import QApplication, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from core import game_loop


class GameBar(QWidget):
    def __init__(self, open_panel=None):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        box = QVBoxLayout(self)
        box.setContentsMargins(12, 8, 8, 8)
        row = QHBoxLayout()
        self.label = QLabel("Game Pilot")
        row.addWidget(self.label)
        self.now = QPushButton("Start now")
        self.now.clicked.connect(game_loop.start_now)
        self.stop = QPushButton("■  STOP PLAYING")
        self.stop.setObjectName("stop")
        self.stop.clicked.connect(game_loop.stop)
        row.addWidget(self.now)
        row.addWidget(self.stop)
        if open_panel:
            b = QPushButton("Open")
            b.clicked.connect(open_panel)
            row.addWidget(b)
        box.addLayout(row)
        hint = QLabel("While he's playing: press F12 (or Fn+F12), or Alt+Tab out and click STOP.")
        hint.setObjectName("hint")
        box.addWidget(hint)
        self.setStyleSheet(
            "GameBar{background:#10060c;border:1px solid #b0324a;} QLabel{color:#fff;} "
            "QLabel#hint{color:#c9a;font-size:11px;} QPushButton{background:#2a1220;color:#fff;"
            "border:1px solid #7a3148;border-radius:6px;padding:5px 12px;} "
            "QPushButton#stop{background:#c4162f;border-color:#ff6b7f;font-weight:700;}")
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(300)

    def refresh(self) -> None:
        s = game_loop.state()
        if not s["running"]:
            if self.isVisible():
                self.hide()
            return
        self.label.setText(f"Game Pilot · {s['status'][:64]}")
        self.now.setVisible(s["status"].startswith("starting in"))
        self.adjustSize()
        if not self.isVisible():
            area = QApplication.primaryScreen().availableGeometry()
            self.move(area.center().x() - self.width() // 2, area.top() + 6)
            self.show()
