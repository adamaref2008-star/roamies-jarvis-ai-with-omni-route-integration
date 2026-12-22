"""The window that fills with a diagram while you explain."""
from __future__ import annotations

import threading
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QVBoxLayout,
                             QWidget)

from core import livenotes

TONES = ("#8fe3ff", "#ffe27a", "#8dffc0", "#ff8fc7", "#b9a2ff", "#ffb37a")
BOX_W, BOX_H, GAP_X, GAP_Y = 176, 52, 46, 14


def layout(nodes: list, flow: bool) -> dict:
    """id -> (x, y, tone). Flow: straight down. Mind map: a tree growing to the right, never overlapping."""
    if flow:
        return {n["id"]: (40, 20 + i * (BOX_H + 34), i % len(TONES)) for i, n in enumerate(nodes)}
    kids: dict[str, list] = {}
    for n in nodes:
        kids.setdefault(n["parent"], []).append(n["id"])
    spots, row = {}, [0]

    def place(nid, depth, tone):
        below = kids.get(nid, [])
        if not below:
            y = 20 + row[0] * (BOX_H + GAP_Y)
            row[0] += 1
        else:
            ys = [place(child, depth + 1, tone if depth else i % len(TONES)) for i, child in enumerate(below)]
            y = (ys[0] + ys[-1]) / 2
        spots[nid] = (20 + depth * (BOX_W + GAP_X), y, tone)
        return y
    for i, top in enumerate(kids.get("", [])):
        place(top, 0, i % len(TONES))
    return spots


class Diagram(QWidget):
    def __init__(self):
        super().__init__()
        self.map: dict = {}
        self.spots: dict = {}
        self.born: dict = {}
        self.setMinimumSize(520, 360)

    def show_map(self, data: dict) -> None:
        self.map = data
        self.spots = layout(data["nodes"], data["kind"] == "flow")
        wide = max(x for x, _y, _t in self.spots.values()) + BOX_W + 20
        tall = max(y for _x, y, _t in self.spots.values()) + BOX_H + 20
        self.setMinimumSize(int(max(520, wide)), int(max(360, tall)))
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(self.rect(), QColor("#0b101c"))
        if not self.map:
            p.setPen(QColor("#7d8aab"))
            p.drawText(self.rect(), int(Qt.AlignmentFlag.AlignCenter),
                       "Start explaining. Your diagram appears here.")
            return
        flow, nodes = self.map["kind"] == "flow", self.map["nodes"]
        links = ([(a["id"], b["id"]) for a, b in zip(nodes, nodes[1:])] if flow
                 else [(n["parent"], n["id"]) for n in nodes if n["parent"]])
        for start, end in links:
            x1, y1, _ = self.spots[start]
            x2, y2, tone = self.spots[end]
            p.setPen(QPen(QColor(TONES[tone]), 2.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            if flow:
                tip = QPointF(x2 + BOX_W / 2, y2)
                p.drawLine(QPointF(x1 + BOX_W / 2, y1 + BOX_H), tip)
                p.drawLine(tip, tip + QPointF(-6, -8))
                p.drawLine(tip, tip + QPointF(6, -8))
            else:
                a, b = QPointF(x1 + BOX_W, y1 + BOX_H / 2), QPointF(x2, y2 + BOX_H / 2)
                path = QPainterPath(a)
                path.cubicTo(a + QPointF(GAP_X / 2, 0), b - QPointF(GAP_X / 2, 0), b)
                p.drawPath(path)
        font = QFont(p.font())
        font.setPixelSize(13)
        p.setFont(font)
        for n in nodes:
            x, y, tone = self.spots[n["id"]]
            box = QRectF(x, y, BOX_W, BOX_H)
            fill = QColor(TONES[tone])
            fill.setAlpha(45)
            p.setBrush(fill)
            pen = QPen(QColor(TONES[tone]), 2)
            if n.get("draft"):                       # your words, not yet organised
                pen.setStyle(Qt.PenStyle.DashLine)
                fill.setAlpha(18)
                p.setBrush(fill)
            p.setPen(pen)
            p.drawRoundedRect(box, 12, 12)
            p.setPen(QColor("#f1f5ff"))
            p.drawText(box.adjusted(8, 3, -8, -3),
                       int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWordWrap), n["text"])


class NotesPanel(QWidget):
    done = pyqtSignal(object)
    stopped = pyqtSignal()

    def __init__(self, ask=livenotes.ask_model, stream=None, on_screen: bool = False):
        super().__init__(None, Qt.WindowType.Window | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWindowTitle("Live notes")
        self.resize(760, 640)
        self.setStyleSheet(
            "QWidget{background:#0b101c;color:#e9eefb;font-size:14px;} "
            "QPushButton{background:#17213a;border:1px solid #2d3c60;border-radius:10px;padding:8px 14px;} "
            "QLineEdit{background:#121a2b;border:1px solid #2d3c60;border-radius:10px;padding:8px;}")
        self.ask = ask
        self.on_screen, self.overlay = on_screen, None
        self.stream = stream or (livenotes.stream_model if ask is livenotes.ask_model else None)
        self.session: livenotes.Session | None = None
        self._busy = False
        self.say_aloud = None              # set by the app: speak an explanation
        self._reading, self._read_at = False, 0.0
        self.grab_screen = None
        self.done.connect(lambda finish: finish())
        box = QVBoxLayout(self)
        self.status = QLabel()
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        box.addWidget(self.status)
        area = self.area = QScrollArea()
        area.setWidgetResizable(True)
        self.diagram = Diagram()
        area.setWidget(self.diagram)
        box.addWidget(area, 1)
        self.review = QLabel()
        self.review.setTextFormat(Qt.TextFormat.PlainText)
        self.review.setWordWrap(True)
        self.review.hide()
        box.addWidget(self.review)
        self.typed = QLineEdit()
        self.typed.setPlaceholderText("Or type part of your explanation and press Enter")
        self.typed.returnPressed.connect(self._typed)
        box.addWidget(self.typed)
        row = QHBoxLayout()
        for label, slot in (("Check me", self.check), ("Save notes", self.save), ("Stop", self.stop)):
            button = QPushButton(label)
            button.clicked.connect(lambda _=False, s=slot: s())
            row.addWidget(button)
        box.addLayout(row)
        self._tick = QTimer(self)                  # redraw at most every few seconds
        self._tick.timeout.connect(self.refresh)

    @property
    def listening(self) -> bool:
        return self.session is not None and self._tick.isActive()

    def start(self, topic: str = "") -> None:
        self.session = livenotes.Session(topic)
        self.diagram.map = {}
        self.diagram.update()
        self.review.hide()
        self._say(f"Listening. Explain {self.session.topic or 'your topic'} out loud.")
        self._tick.start(500)
        if not self.on_screen:
            self.show()
            self.raise_()
            return
        self._ensure_overlay()
        self.overlay.ink.caption = "Just talk, or press Read my screen"
        self.hide()
        self.overlay.show()

    def _ensure_overlay(self) -> None:
        if self.overlay is None:
            from gui.notes_overlay import Overlay
            self.overlay = Overlay([("📖 Read my screen", self.read_screen, "Explain what you're looking at"),
                                    ("🎙 I'll explain", self.start, "Talk, and it draws what you say"),
                                    ("✅ Check me", self.check, "What did I get wrong or miss?"),
                                    ("💾 Save", self.save, "Keep these notes"),
                                    ("⌨ Type", self.show_window, "Type instead of talking"),
                                    ("✕", self.dismiss, "Close the notes")])
        self.overlay.ink.clear()

    def read_screen(self, text: str = "") -> None:
        """Notes about what's on the screen (or about some text), with nothing to type or say first."""
        if self._reading or time.monotonic() - self._read_at < 6:
            return                                   # asked twice at once: by voice and by the assistant
        from core import screennotes
        self._reading, self._read_at = True, time.monotonic()
        self._tick.stop()                            # this isn't the user's own explanation
        session = self.session = livenotes.Session()
        self.review.hide()
        if self.on_screen:
            self.hide()
            self._ensure_overlay()
            self.overlay.hide()                      # not in its own picture
        else:
            self.show()

        def appear():
            if self.on_screen:
                self.overlay.show()
            self._say("Reading it…" if not text else "Making notes…")

        def show(part):
            self.done.emit(lambda: session is self.session and self._draw(part))

        def work():
            image = None
            if not text:
                image = (self.grab_screen or screennotes.grab)()
            self.done.emit(appear)
            return screennotes.explain(image, text, show, self.ask if self.ask is not livenotes.ask_model else None)

        def finish(made):
            self._reading = False
            if session is not self.session:
                return
            if not made:
                appear()
                self._say("I couldn't read that just now. Press Read my screen to try again.")
                return
            lines = made.pop("explain")
            session.map, session.said = made, lines or [made["title"]]
            session._built = session.words()
            self._draw(made)
            self._say(made["title"])
            self.review.setText("\n\n".join(lines))
            self.review.setVisible(bool(lines))
            if self.overlay is not None and self.overlay.visible():
                self.overlay.ink.review = lines
                self.overlay.ink.update()
            if lines and self.say_aloud:
                self.say_aloud("Explain this to the user briefly in your own manner; the notes are on their "
                               "screen: " + " ".join(lines))
        QTimer.singleShot(220, lambda: self._run(work, finish))

    def _draw(self, data: dict) -> None:
        self.diagram.show_map(data)
        if self.overlay is not None and self.overlay.visible():
            self.overlay.ink.show_map(data)

    def _say(self, text: str) -> None:
        """The status line, in the window and on the screen."""
        self.status.setText(text)
        if self.overlay is not None and self.overlay.visible():
            self.overlay.ink.caption = text[-110:]
            self.overlay.ink.update()

    def show_window(self) -> None:
        self.show()
        self.raise_()
        self.activateWindow()
        self.typed.setFocus()

    def dismiss(self) -> None:
        """Take the drawing off the screen and stop listening."""
        self.stop()
        if self.overlay is not None:
            self.overlay.hide()
        self.hide()

    def heard(self, text: str) -> None:
        if self.listening and self.session.add(text):
            self._say(f"Listening… {self.session.words()} words so far.")
            self._paint()
            self.refresh()

    def hearing(self, piece: str) -> None:
        """Words as they are recognised, mid-sentence."""
        if self.listening:
            self.session.hear(piece)
            self._say("Hearing: " + self.session.partial[-90:])
            self._paint()                              # at once, without waiting for the AI
            self.refresh()

    def _paint(self, base: dict | None = None, after: int | None = None) -> None:
        data = self.session.with_draft(base, after)
        if not data:
            return
        self.diagram.show_map(data)
        if self.overlay is not None and self.overlay.visible():
            self.overlay.ink.show_map(data)
        last = data["nodes"][-1]
        if last.get("draft"):                          # keep the newest words in view
            x, y, _tone = self.diagram.spots[last["id"]]
            self.area.ensureVisible(int(x + BOX_W / 2), int(y + BOX_H / 2), BOX_W // 2, BOX_H)

    def _typed(self) -> None:
        text = self.typed.text()
        self.typed.clear()
        if self.session is None:
            self.start()
        self.heard(text)

    def _run(self, work, finish) -> None:
        def go():
            try:
                result = work()
            except Exception as e:
                print(f"[Notes] {e}")
                result = None
            self.done.emit(lambda: finish(result))
        threading.Thread(target=go, daemon=True, name="live-notes").start()

    def refresh(self, force: bool = False) -> None:
        session = self.session
        if session is None or self._busy or not (session.due() or force):
            return
        self._busy = True

        start, count = time.monotonic(), session.words()

        def show(part):                          # boxes appear while the reply is still coming
            self.done.emit(lambda: session is self.session and self._paint(part, count))

        def finish(made):
            self._busy = False
            if made and session is self.session:
                self._paint()
                self.setWindowTitle(f"Live notes: {made['title']}  (AI took {time.monotonic() - start:.1f}s)")
        self._run(lambda: session.build(self.ask, self.stream, show), finish)

    def check(self) -> None:
        session = self.session
        if session is None or not session.text():
            self._say("Explain something first, then press Check me.")
            return
        self._say("Checking what you said…")
        self.refresh(force=True)

        def finish(result):
            if session is not self.session:
                return
            if not result:
                self._say("I couldn't check it just now. Try again.")
                return
            lines = [f"{mark} {x}" for key, mark in (("right", "✅"), ("wrong", "❌"), ("missing", "➕"))
                     for x in result[key]]
            if result["question"]:
                lines.append("❓ " + result["question"])
            self.review.setText("\n".join(lines) or "Nothing to correct that I'm sure of.")
            self.review.show()
            if self.overlay is not None and self.overlay.visible():
                self.overlay.ink.review = lines[:10] or ["Nothing to correct that I'm sure of."]
            self._say("Here's how that went.")
        topic = session.topic or session.map.get("title", "")
        self._run(lambda: session.check(self.ask, livenotes.lecture_for(topic)), finish)

    def save(self) -> None:
        if self.session is None or not self.session.text():
            self._say("Nothing to save yet.")
            return
        self._say(f"Saved to {self.session.save()}")

    def stop(self) -> None:
        if self.listening:
            self._tick.stop()
            self.refresh(force=True)
            self._say("Stopped listening. You can still press Check me or Save.")
            self.stopped.emit()

    def closeEvent(self, event):
        if self.overlay is None or not self.overlay.visible():     # otherwise only the window goes
            self.stop()
        super().closeEvent(event)
