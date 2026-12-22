"""gui/game_panel.py — the GAME button's window: tell him what to do, watch him do it."""
from __future__ import annotations

import threading

from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtWidgets import (QApplication, QDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QSpinBox,
                             QVBoxLayout, QWidget)

from gui.theme import C


class StopBar(QWidget):
    """Stays on top while he plays, so there is always a way to stop him."""

    def __init__(self, panel: "GamePanel"):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.panel = panel
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 6, 6, 6)
        self.label = QLabel("Game Pilot")
        row.addWidget(self.label)
        self.now = None
        for text, fn in (("Start now", self._start), ("■ Stop", panel._stop), ("Open", panel.reopen)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
            if self.now is None:
                self.now = b
        self.setStyleSheet("QWidget{background:#10060c;} QLabel{color:#fff;} QPushButton{background:#3a1020;"
                           "color:#fff;border:1px solid #b0324a;border-radius:6px;padding:4px 10px;}")


    def _start(self) -> None:
        from core import game_loop
        game_loop.start_now()


class GamePanel(QDialog):
    def __init__(self, parent=None, run_tool=None):
        super().__init__(parent)
        self._run = run_tool or (lambda p: None)
        self.setWindowTitle("Game Pilot")
        self.setModal(False)
        self.setMinimumWidth(520)
        v = QVBoxLayout(self)
        v.setContentsMargins(20, 18, 20, 18)
        v.setSpacing(10)
        title = QLabel("GAME PILOT")
        title.setObjectName("title")
        v.addWidget(title)
        self.goal = QLineEdit()
        self.goal.setPlaceholderText("What should I do? e.g. chop wood and build a small house")
        self.game = QLineEdit()
        self.game.setPlaceholderText("Which game? (optional: I read it from the window)")
        v.addWidget(self.goal)
        v.addWidget(self.game)
        row = QHBoxLayout()
        row.addWidget(QLabel("Play for"))
        self.minutes = QSpinBox()
        self.minutes.setRange(1, 120)
        self.minutes.setValue(30)
        self.minutes.setSuffix(" min")
        row.addWidget(self.minutes)
        row.addStretch(1)
        v.addLayout(row)
        row = QHBoxLayout()
        for text, fn, name in (("▶  Play", self._play, "go"), ("Watch and coach", self._watch, ""),
                               ("Study this game", self._research, ""), ("■  Stop", self._stop, "stop")):
            b = QPushButton(text)
            b.setObjectName(name or "act")
            b.clicked.connect(fn)
            row.addWidget(b)
        v.addLayout(row)
        row = QHBoxLayout()
        for text, fn in (("Test movement", self._test), ("✕  Cancel research", self._cancel)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        v.addLayout(row)
        self.state = QLabel("Idle.")
        self.state.setWordWrap(True)
        v.addWidget(self.state)
        hint = QLabel("Press Play, then click into your game. F12 stops me at any time. I only press keys while "
                      "the game is in front, and I stop at purchase windows. If a game runs as administrator, "
                      "start me as administrator too.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        v.addWidget(hint)
        self.setStyleSheet(f"""
            QDialog {{ background: {C.BG}; }} QLabel {{ color: {C.TEXT}; }}
            #title {{ color: {C.PRI}; font-size: 18px; font-weight: 600; letter-spacing: 6px; }}
            #hint {{ color: {C.TEXT_DIM}; font-size: 11px; }}
            QLineEdit, QSpinBox {{ background: {C.PANEL2}; color: {C.WHITE}; border: 1px solid {C.BORDER_A};
                                   border-radius: 6px; padding: 8px; }}
            QPushButton {{ background: {C.PRI_GHO}; color: {C.PRI}; border: 1px solid {C.BORDER_B};
                           border-radius: 6px; padding: 9px 14px; }}
            QPushButton:hover {{ border-color: {C.PRI}; color: {C.WHITE}; }}
            QPushButton#go {{ background: {C.PRI_DIM}; color: {C.WHITE}; font-weight: 600; }}
            QPushButton#stop {{ background: #2a0610; color: #ff8090; border-color: #7a1828; }}
        """)
        t = QTimer(self)
        t.timeout.connect(self._refresh)
        t.start(1000)

    def _play(self) -> None:
        goal = self.goal.text().strip()
        if not goal:
            self.state.setText("Tell me what to do in the game first.")
            return
        # Pressing this button yourself is the go-ahead, so no second CONFIRM.
        from core import game_pilot
        out = game_pilot.play(goal, self.game.text().strip(), self.minutes.value(),
                              getattr(self.parent(), "_player_ui", None), clicked=True)
        self.state.setText(out)
        if out.startswith("Playing"):
            self._away()

    def _watch(self) -> None:
        self._run({"action": "watch", "on": True, "game": self.game.text().strip()})
        self.state.setText("Watching. I'll speak when something matters.")

    def _research(self) -> None:
        self._run({"action": "research", "game": self.game.text().strip()})
        self.state.setText("Studying the game. What I learn is saved for next time.")

    def _away(self) -> None:
        """Out of the game's way, leaving the stop bar."""
        if getattr(self, "bar", None) is None:
            self.bar = StopBar(self)
        self.hide()
        self.bar.adjustSize()
        screen = QApplication.primaryScreen().availableGeometry()
        self.bar.move(screen.center().x() - self.bar.width() // 2, screen.top() + 6)
        self.bar.show()

    def reopen(self) -> None:
        if getattr(self, "bar", None) is not None:
            self.bar.hide()
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _test(self) -> None:
        """Walk forward for a moment, no AI: shows whether the game takes my keys."""
        self.state.setText("Get your game ready. I'll walk forward after the countdown.")
        player = getattr(self.parent(), "_player_ui", None)

        def go():
            from core import game_loop
            game_loop.move(["w"], 1.5, 0, player, delay=game_loop.START_DELAY)

        threading.Thread(target=go, daemon=True, name="game-test").start()
        QTimer.singleShot(300, self._away)        # the bar shows the countdown

    def _cancel(self) -> None:
        try:
            from core import game_pilot
            n = game_pilot.cancel_research()
            self.state.setText(f"Cancelled {n} research task(s)." if n else "No research is running.")
        except Exception as e:
            self.state.setText(f"Couldn't cancel: {e}")

    def _stop(self) -> None:
        from core import game_loop, game_pilot
        game_loop.stop()                      # at once, not through a worker
        game_pilot.watch(False)
        self._cancel()
        self.state.setText("Stopped.")

    def _refresh(self) -> None:
        bar = getattr(self, "bar", None)
        if bar is not None and bar.isVisible():
            from core import game_loop
            s = game_loop.state()
            bar.label.setText(f"Game Pilot · {s['status'][:64]}")
            bar.now.setVisible(s["status"].startswith("starting in"))
            bar.adjustSize()
            if not s["running"]:
                self.reopen()
        if not self.isVisible() or self.isMinimized():
            return
        try:
            from core import game_pilot
            s = game_pilot.status()
        except Exception:
            return
        if s["playing"]:
            self.state.setText(f"{s['game'] or 'Your game'} · {s['status']} · turn {s['step']}\n{s['last']}")
        elif s["watching"]:
            self.state.setText(f"Watching {s['watch_game']}: {s['watch_state']}")
        elif s.get("status", "").startswith("idle: "):
            self.state.setText("Stopped: " + s["status"][6:])
