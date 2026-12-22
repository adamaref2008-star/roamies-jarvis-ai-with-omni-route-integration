"""Mini Roamie: the assistant shrunk to a little chat box or a bubble.

Typing here is the same conversation as the main window. While it is open the assistant
answers in text only; it can still draw on the screen.
"""
from __future__ import annotations

import html
import sys

from PyQt6.QtCore import QPoint, QRect, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QGuiApplication, QKeySequence, QPainter, QRadialGradient, QShortcut
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QLineEdit, QPushButton, QTextBrowser, QVBoxLayout, QWidget

BOX, BUBBLE = (320, 380), (64, 64)


class MiniChat(QWidget):
    asked = pyqtSignal(str)
    mode_wanted = pyqtSignal(str)                 # "full" | "small" | "bubble"

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.name, self.color = "JARVIS", "#3fd0ff"
        self.mode = "small"
        self._lines: list[str] = []
        self._drag: QPoint | None = None
        self._pressed_at = QPoint()
        self.setStyleSheet(
            "QWidget#card{background:#0c111b;border:1px solid #2a3855;border-radius:14px;} "
            "QLabel{color:#e8eefc;font-weight:700;} QTextBrowser{background:transparent;color:#dbe4f7;border:none;} "
            "QLineEdit{background:#161f31;color:#ffffff;border:1px solid #2a3855;border-radius:9px;padding:8px;} "
            "QPushButton{background:#161f31;color:#cfd9f2;border:none;border-radius:8px;padding:4px 9px;} "
            "QPushButton:hover{background:#263553;}")
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.card = QWidget()
        self.card.setObjectName("card")
        root.addWidget(self.card)
        box = QVBoxLayout(self.card)
        head = QHBoxLayout()
        self.title = QLabel(self.name)
        head.addWidget(self.title)
        head.addStretch()
        for text, mode, tip in (("–", "bubble", "Shrink to a bubble"), ("⤢", "full", "Full window  [Ctrl+Shift+M]")):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, m=mode: self.mode_wanted.emit(m))
            head.addWidget(b)
        box.addLayout(head)
        self.view = QTextBrowser()
        box.addWidget(self.view)
        self.input = QLineEdit()
        self.input.setPlaceholderText("Type here. Try: where do I click?")
        self.input.returnPressed.connect(self._send)
        box.addWidget(self.input)
        QShortcut(QKeySequence("Escape"), self, activated=lambda: self.mode_wanted.emit("bubble"))
        self._idle = QTimer(self)
        self._idle.timeout.connect(self._fade)
        self._idle.start(400)

    # ── conversation ──
    def set_assistant(self, name: str, color: str) -> None:
        self.name, self.color = name or "JARVIS", color or "#3fd0ff"
        self.title.setText(self.name)
        self.title.setStyleSheet(f"color:{self.color};font-size:14px;")
        self.update()

    def feed(self, line: str) -> None:
        """One line of the app's log: keep what was said and anything that went wrong."""
        t = str(line or "")
        who, _, text = t.partition(":")
        if who == "You":
            colour = "#9fb0d0"
        elif who.lower() == self.name.lower():
            colour = self.color
        elif who == "ERR" or "not connected" in t or "I'm asleep" in t:
            who, text, colour = "Note", text, "#ff8a8a"
        else:
            return
        self._lines.append(f'<p style="margin:6px 0;"><b style="color:{colour}">{html.escape(who)}</b><br>'
                           f'{html.escape(text.strip())}</p>')
        del self._lines[:-40]
        self.view.setHtml("".join(self._lines))
        bar = self.view.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _send(self) -> None:
        text = self.input.text().strip()
        if text:
            self.input.clear()
            self.feed("You: " + text)
            self.asked.emit(text)

    # ── size and place ──
    def show_mode(self, mode: str) -> None:
        first = not self.isVisible()
        centre = self.geometry().bottomRight()
        self.mode = mode
        w, h = BUBBLE if mode == "bubble" else BOX
        self.card.setVisible(mode != "bubble")
        self.setFixedSize(w, h)
        area = self._area()
        if first:
            self.move(area.right() - w - 24, area.bottom() - h - 24)
        else:
            self.move(self._inside(QPoint(centre.x() - w + 1, centre.y() - h + 1), w, h))
        self.show()
        self.raise_()
        if mode != "bubble":
            self.activateWindow()
            self.input.setFocus()
        self.update()

    def _area(self) -> QRect:
        screen = QGuiApplication.screenAt(self.geometry().center()) or QGuiApplication.primaryScreen()
        return screen.availableGeometry()

    def _inside(self, p: QPoint, w: int, h: int) -> QPoint:
        a = self._area()
        return QPoint(max(a.left(), min(p.x(), a.right() - w)), max(a.top(), min(p.y(), a.bottom() - h)))

    def avoid(self, rects: list) -> None:
        """Move to a free corner if it is sitting on something that is being drawn on."""
        if not self.isVisible():
            return
        marks = [QRect(*(int(v) for v in r)) for r in rects if len(r) == 4]
        if not any(self.geometry().intersects(m) for m in marks):
            return
        a, w, h = self._area(), self.width(), self.height()
        corners = [QPoint(x, y) for x in (a.right() - w - 24, a.left() + 24) for y in (a.bottom() - h - 24, a.top() + 24)]
        self.move(min(corners, key=lambda c: sum(QRect(c.x(), c.y(), w, h).intersects(m) for m in marks)))

    def _fade(self) -> None:
        if not self.isVisible():
            return
        busy = self.underMouse() or (self.mode != "bubble" and self.isActiveWindow())
        self.setWindowOpacity(1.0 if busy else 0.62)

    def paintEvent(self, _):
        if self.mode != "bubble":
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        g = QRadialGradient(32, 28, 34)
        g.setColorAt(0, QColor("#ffffff"))
        g.setColorAt(0.35, QColor(self.color))
        g.setColorAt(1, QColor("#0c111b"))
        p.setBrush(g)
        p.setPen(QColor(self.color))
        p.drawEllipse(3, 3, 58, 58)

    # drag anywhere that is not a control; a plain click on the bubble opens it
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._pressed_at = e.globalPosition().toPoint()
            self._drag = self._pressed_at - self.pos()

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        moved = (e.globalPosition().toPoint() - self._pressed_at).manhattanLength()
        self._drag = None
        if self.mode == "bubble" and moved < 6:
            self.mode_wanted.emit("small")


def fullscreen_app() -> bool:
    """Windows: is another program covering its whole monitor (a game, a video)?"""
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        import os
        from ctypes import wintypes
        u = ctypes.windll.user32
        u.GetForegroundWindow.restype = wintypes.HWND
        u.MonitorFromWindow.restype = wintypes.HANDLE
        hwnd = u.GetForegroundWindow()
        if not hwnd or hwnd in (u.GetDesktopWindow(), u.GetShellWindow()):
            return False
        pid = wintypes.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        cls = ctypes.create_unicode_buffer(64)
        u.GetClassNameW(hwnd, cls, 64)
        if pid.value == os.getpid() or cls.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
            return False

        class Info(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("monitor", wintypes.RECT), ("work", wintypes.RECT),
                        ("flags", wintypes.DWORD)]
        info, rect = Info(), wintypes.RECT()
        info.size = ctypes.sizeof(Info)
        u.GetWindowRect(hwnd, ctypes.byref(rect))
        u.GetMonitorInfoW(wintypes.HANDLE(u.MonitorFromWindow(hwnd, 2)), ctypes.byref(info))
        m = info.monitor
        return rect.left <= m.left and rect.top <= m.top and rect.right >= m.right and rect.bottom >= m.bottom
    except Exception:
        return False
