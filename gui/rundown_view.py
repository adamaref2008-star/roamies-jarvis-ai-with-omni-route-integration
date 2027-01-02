"""gui/rundown_view.py — "give me an update", on screen.

The assistant's core listens and moves with its voice on the left; on the right an agenda fills in,
one card per thing said, each with its numbers drawn. Every assistant has its own colours, core and
card shape. All original to this app. Qt thread only.
"""
from __future__ import annotations

import math
import threading
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QRadialGradient
from PyQt6.QtWidgets import QWidget

from core import rundown
from gui import cores, morph, reactors
from gui.style import px_font

LOOKS = {"jarvis": {"name": "JARVIS", "accent": "#35c8ff", "pale": "#d8f4ff", "back": "#04121f", "warn": "#ffb020", "card": "cut"},
         "friday": {"name": "FRIDAY", "accent": "#ffa22e", "pale": "#fff0d0", "back": "#160c03", "warn": "#ff4d6d", "card": "tab"},
         "nova": {"name": "EV", "accent": "#e45cff", "pale": "#f8deff", "back": "#140719", "warn": "#ffb020", "card": "pill"},
         "ultron": {"name": "ULTRON", "accent": "#ff2e45", "pale": "#ffd6da", "back": "#110205", "warn": "#ffd23f", "card": "shard"}}
GAP = 0.20                                    # a breath between two things said


def _c(h: str, a: float = 1.0) -> QColor:
    c = QColor(h)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


def _ease(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * u * (u * (u * 6 - 15) + 10)       # starts and stops without a jerk


class RundownView(QWidget):
    act = pyqtSignal(str)                     # a button's sentence, for the assistant
    closed = pyqtSignal()

    def __init__(self, parent: QWidget, who: str, data: dict, player=None, voiced: bool = True):
        super().__init__(parent)
        self.who = who if who in LOOKS else "jarvis"
        self.look = LOOKS[self.who]
        self.beats = rundown.beats(self.who, data)
        self.player = player
        self.lengths = [rundown.seconds_for(b["say"]) for b in self.beats]
        self.reader = None                    # core/readaloud: the lines, as they are being made
        self._loud = None                     # how loud the clip is right now, None without one
        self._pos = None                      # (beat, when it started)
        self._done_at = None                  # when the last line ended
        self._smooth = 0.08
        self._live_silent = False             # the live voice did not answer: stop waiting for it
        self.note = "getting my voice ready…"
        self.fixed_t = None                   # tests pin the clock
        self._born = time.monotonic()
        self._go = None                       # when the reading started
        self._hot: list = []                  # (rect, sentence) for the buttons on screen
        # On the main screen's own centre it plays as a cutscene there: no page of its own,
        # the reactor moves up, becomes each topic, and goes back where it was.
        self.inline = callable(getattr(parent, "core_geometry", None))
        self._leaving = None                  # when the glide back began
        self._stop = threading.Event()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        if self.inline:
            parent.briefing = True            # the screen leaves its centre to us
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._tick)
        self.setGeometry(parent.rect())
        self.show()
        self.raise_()
        self.setFocus()
        self._tmr.setTimerType(Qt.TimerType.PreciseTimer)
        self._tmr.start(16)
        if voiced:
            from core import readaloud
            self.reader = readaloud.Reader(self.who, [b["say"] for b in self.beats], self._stop, self._log)
            self.reader.start()
        threading.Thread(target=self._speak, daemon=True, name="rundown-say").start()

    # ── voice ────────────────────────────────────────────────────────────────
    # The lines are read over one connection and played while they are still arriving
    # (core/readaloud). A line that can't be made is said by the live voice instead.
    def _log(self, text: str) -> None:
        write = getattr(self.player, "write_log", None)
        if callable(write):
            write(text)

    def _start_beat(self, i: int, length: float) -> None:
        self.lengths[i] = length
        self._pos = (i, time.monotonic())
        self._go = self._go or self._pos[1]
        self.note = ""

    def _hold(self, on: bool) -> None:
        """While we speak: the live voice waits, and the mic doesn't hear the speakers."""
        from core import switch_talk
        switch_talk._mic(self.player, on)
        switch_talk._voice(self.player, on)

    def _wait_quiet(self) -> None:
        """Let whoever is mid-sentence finish, without the long pause a switch leaves."""
        state = getattr(self.player, "speech_state", None)
        start = quiet = time.monotonic()
        while callable(state) and time.monotonic() - start < 8.0 and not self._stop.is_set():
            if state()[0]:
                quiet = time.monotonic()
            elif time.monotonic() - quiet >= 0.2:
                return
            time.sleep(0.03)

    def _speak(self) -> None:
        """Say the lines in order, moving the screen along with whoever is saying them."""
        from core import banter, switch_talk
        speaker = None
        try:
            with switch_talk._speaker:
                self._wait_quiet()
                self._hold(True)
                if self.reader is not None:
                    speaker = self._open_speaker()    # opened while the first line is on its way
                for i, beat in enumerate(self.beats):
                    if self._stop.is_set():
                        return
                    if speaker is not None and self._play_line(i, speaker):
                        continue
                    self._loud = None
                    switch_talk._voice(self.player, False)      # only the voice: with the mic open it would hear itself and stop
                    said = self._say_live(i, banter.say_this(beat["say"]))
                    switch_talk._voice(self.player, True)
                    if not said:
                        self._start_beat(i, rundown.seconds_for(beat["say"]))
                        self.note = "no voice right now: reading it on screen"
                        self._stop.wait(self.lengths[i])
        except Exception as e:
            print(f"[Update] speaking stopped: {e}")
        finally:
            if speaker is not None:
                try:
                    speaker.abort() if self._stop.is_set() else speaker.stop()     # stop() plays out the rest
                    speaker.close()
                except Exception:
                    pass
            self._loud = None
            self._hold(False)
            self._done_at = time.monotonic()

    def _open_speaker(self):
        from core import readaloud
        try:
            import sounddevice as sd
            out = sd.OutputStream(samplerate=readaloud.RATE, channels=1, dtype="int16")
            out.start()
            return out
        except Exception as e:
            self._log(f"SYS: Update voice — the speakers could not be opened ({str(e)[:70]}).")
            return None

    def _play_line(self, i: int, speaker) -> bool:
        """Play a line as it arrives. False if it can't be had, or broke off part way."""
        import numpy as np

        from core import readaloud
        line, played, rate = self.reader.lines[i], 0, readaloud.RATE
        take = line.takes
        for piece in line.blocks(self._stop, wait=11.0 if i else 7.0):      # later lines have time for a new connection
            if line.takes != take:                    # it broke off: the sentence starts over
                take = line.takes
                if played:
                    speaker.write(np.zeros((int(rate * GAP), 1), dtype=np.int16))
                played = 0
            if not played:
                self._start_beat(i, rundown.seconds_for(line.text))
            speaker.write(piece.reshape(-1, 1))       # returns once there is room for more
            played += len(piece)
            self._loud = min(1.0, float(np.abs(piece.astype(np.int32)).mean()) / 5000)
            if line.done:                             # its real length is known now
                self.lengths[i] = max(played, len(line.pcm) // 2) / rate + GAP
        if self._stop.is_set():
            return True
        if line.failed or not played:
            return False
        self._loud = 0.0
        speaker.write(np.zeros((int(rate * GAP), 1), dtype=np.int16))
        return True

    def _say_live(self, i: int, words: str) -> bool:
        """The assistant that is already connected says it. False if it never starts."""
        say = getattr(self.player, "request_say", None)
        state = getattr(self.player, "speech_state", None)
        if self._live_silent or not callable(say) or not callable(state):
            return False
        say(words)
        asked = time.monotonic()
        while not state()[0]:
            if self._stop.wait(0.05) or time.monotonic() - asked > 6.0:
                self._live_silent = not self._stop.is_set()
                return self._stop.is_set()
        self._start_beat(i, rundown.seconds_for(self.beats[i]["say"]))
        quiet = None
        while not self._stop.wait(0.05) and time.monotonic() - self._pos[1] < 30.0:
            if state()[0]:
                quiet = None
            elif quiet is None:
                quiet = time.monotonic()
            elif time.monotonic() - quiet > 0.7:
                break
        return True

    def _level(self, i: int, into: float) -> float:
        """How loud the voice is right now, 0..1, eased so nothing jumps."""
        raw = 0.08
        if self._loud is not None:
            raw = max(0.08, self._loud)
        elif self._pos is not None and into < self.lengths[i]:
            raw = 0.25 + 0.2 * abs(math.sin(into * 5.1)) * abs(math.sin(into * 1.7))
        self._smooth += (raw - self._smooth) * 0.22
        return self._smooth

    # ── time ─────────────────────────────────────────────────────────────────
    def at_now(self) -> tuple[int, float]:
        """Which beat is being said and how far into it."""
        if self.fixed_t is not None:
            return self.at(self.fixed_t)
        if self._pos is None:
            return 0, 0.0
        return self._pos[0], time.monotonic() - self._pos[1]

    def at(self, t: float) -> tuple[int, float]:
        """The beat at a time on the planned timeline (tests)."""
        start = 0.0
        for i, length in enumerate(self.lengths):
            if t < start + length:
                return i, t - start
            start += length
        return len(self.beats) - 1, self.lengths[-1]

    def _tick(self) -> None:
        if self.inline:
            if self.geometry() != self.parentWidget().rect():
                self.setGeometry(self.parentWidget().rect())
            if self._leaving is not None:
                if time.monotonic() - self._leaving > 0.6:
                    self._finish()
                    return
            elif self._done_at is not None and self.fixed_t is None:
                stay = 15.0 if self.beats[-1]["actions"] else 3.0      # time to press a button
                if time.monotonic() - self._done_at > stay:
                    self.close_view()
        self.update()

    def close_view(self, now: bool = False) -> None:
        self._stop.set()
        if self.inline and not now and self._leaving is None and self.isVisible():
            self._leaving = time.monotonic()      # glide back first
            self._hot = []
            return
        self._finish()

    def _finish(self) -> None:
        if not self._tmr.isActive() and self.isHidden():
            return
        self._tmr.stop()
        self.hide()
        if self.inline:
            self.parentWidget().briefing = False
            self.parentWidget().update()
        self.closed.emit()
        self.deleteLater()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.close_view()

    def mousePressEvent(self, e):
        for rect, sentence in self._hot:
            if rect.contains(e.position()):
                if sentence:
                    self.act.emit(sentence)
                self.close_view()
                return
        e.accept()                            # nothing underneath should be clicked

    def mouseMoveEvent(self, e):
        over = any(r.contains(e.position()) for r, _ in self._hot)
        self.setCursor(Qt.CursorShape.PointingHandCursor if over else Qt.CursorShape.ArrowCursor)

    # ── drawing ──────────────────────────────────────────────────────────────
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.inline:
            self._paint_inline(p)
            return
        w, h = self.width(), self.height()
        clock = time.monotonic() - self._born
        i, into = self.at_now()
        beat = self.beats[i]
        started = self._pos is not None or self.fixed_t is not None
        warn = beat["kind"] == "attention" and started
        col = self.look["warn"] if warn else self.look["accent"]
        self._hot = []
        self._backdrop(p, w, h, clock, col)
        self._header(p, w, col)

        split = w * 0.47
        cx, cy = split * 0.52, h * 0.41
        r = min(split * 0.30, h * 0.20) * (0.55 + 0.45 * _ease(clock / 0.9))
        level = self._level(i, into) if started else 0.05
        if started and beat["kind"] != "hello":
            # the centre breaks up and rebuilds itself as whatever is being talked about
            before = self.beats[i - 1]["kind"] if i > 1 else "ring"
            self._halo(p, cx, cy, r, level, col)
            morph.paint(p, before, beat["kind"], into, cx, cy, r * 1.15, clock, level, col, self.look["pale"])
            self._bars(p, cx, cy, r, clock, level, col)
        else:
            self._core(p, cx, cy, r, clock, level, col)

        # the headline for what is being said, and the words themselves
        u = _ease(into / 0.45) if started else 0.0
        big = beat["big"] if started else "…"
        self._text(p, QRectF(0, cy + r * 1.42, split, 58), big, 46, _c(self.look["pale"], 0.3 + 0.7 * u),
                   QFont.Weight.Bold)
        self._text(p, QRectF(0, cy + r * 1.42 + 56, split, 22), str(beat.get("sub", "") if started else self.note).upper(),
                   11, _c(col, 0.9), QFont.Weight.DemiBold, spacing=3)
        self._caption(p, QRectF(w * 0.06, h - 112, w * 0.88, 76), beat["say"] if started else "Give me an update.",
                      into / max(0.1, self.lengths[i] - GAP) if started else 1.0, col)
        if started and self.note:
            self._text(p, QRectF(0, h - 30, w, 18), self.note, 10, _c(self.look["pale"], 0.5))
        self._agenda(p, QRectF(split + 10, 78, w - split - 34, h - 208), i if started else -1, into, col)

    def _paint_inline(self, p):
        """The cutscene, on the main screen's own centre."""
        w, h = self.width(), self.height()
        clock = time.monotonic() - self._born
        i, into = self.at_now()
        beat = self.beats[i]
        started = self._pos is not None or self.fixed_t is not None
        col = self.look["warn"] if beat["kind"] == "attention" and started else self.look["accent"]
        away = 0.0 if self._leaving is None else _ease((time.monotonic() - self._leaving) / 0.6)
        inn = _ease((clock if self.fixed_t is None else 9.0) / 1.2) * (1.0 - away)   # 0 = the screen as usual
        self._hot = []

        # the reactor glides from where it sits to its place in the scene
        x0, y0, r0 = self.parentWidget().core_geometry()
        x1, y1, r1 = w / 2, h * 0.25, min(w * 0.17, h * 0.15)
        cx, cy = x0 + (x1 - x0) * inn, y0 + (y1 - y0) * inn
        r = r0 * 0.82 + (r1 - r0 * 0.82) * inn
        level = self._level(i, into) if started else 0.05

        self._rings(p, cx, cy, r, clock, col, self.fixed_t is None, into if started else 9.0, away)
        if started and beat["kind"] != "hello" and self._leaving is None:
            before = self.beats[i - 1]["kind"] if i > 1 else "ring"
            self._halo(p, cx, cy, r, level, col)
            if i == 1 and into < 0.6:                       # the reactor melts into the first cloud
                p.setOpacity(1.0 - _ease(into / 0.6))
                self._core(p, cx, cy, r, clock, level, col, halo=False)
                p.setOpacity(_ease(into / 0.6))
            morph.paint(p, before, beat["kind"], into, cx, cy, r * 1.15, clock, level, col, self.look["pale"])
            p.setOpacity(1.0)
            self._bars(p, cx, cy, r, clock, level, col)
        else:
            self._core(p, cx, cy, r, clock, level, col)

        p.setOpacity(inn)
        self._text(p, QRectF(14, 8, 300, 20), f"{self.look['name']}  ·  YOUR UPDATE", 10, _c(col),
                   QFont.Weight.Bold, Qt.AlignmentFlag.AlignLeft, spacing=3)
        close = QRectF(w - 92, 6, 80, 26)
        if self._leaving is None:
            self._hot.append((close, ""))
        p.setPen(QPen(_c(col, 0.7), 1.2))
        p.setBrush(_c(col, 0.10))
        p.drawRoundedRect(close, 13, 13)
        self._text(p, close, "✕  Close", 11, _c(self.look["pale"]))

        top = y1 + r1 * 1.5
        if started and beat["kind"] == "hello":
            self._text(p, QRectF(0, top + 6, w, 50), beat["big"], 40, _c(self.look["pale"]), QFont.Weight.Bold)
            self._text(p, QRectF(0, top + 56, w, 20), str(beat.get("sub", "")).upper(), 11, _c(col),
                       QFont.Weight.DemiBold, spacing=3)
        elif started:
            box = QRectF(w * 0.07, top, w * 0.86, max(96.0, min(230.0, h - 88 - top)))
            if i > 1 and into < 0.3:                        # the last card drifts up and away
                u = _ease(into / 0.3)
                p.setOpacity(inn * (1 - u))
                self._card(p, box.translated(0, -22 * u), self.beats[i - 1], 9.0, col)
                hot = len(self._hot)
                del self._hot[hot:]
            u = _ease((into - 0.12) / 0.45)
            p.setOpacity(inn * u)
            self._card(p, box.translated(0, (1 - u) * 26), beat, into, col)
            p.setOpacity(inn)
        self._caption(p, QRectF(w * 0.04, h - 80, w * 0.92, 66), beat["say"] if started else "Give me an update.",
                      into / max(0.1, self.lengths[i] - GAP) if started else 1.0, col)
        if started and self.note:
            self._text(p, QRectF(0, h - 16, w, 14), self.note, 9, _c(self.look["pale"], 0.45))
        p.setOpacity(1.0)

    def _rings(self, p, cx, cy, r, clock, col, live, into, away):
        """Shockwaves as the scene starts, as each topic arrives and as it leaves."""
        waves = []
        if live and clock < 1.2:
            waves += [(clock - k * 0.18) / 0.9 for k in range(3)]
        if into < 0.8:
            waves.append(into / 0.8)
        if away > 0:
            waves.append(1.0 - away)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for u in waves:
            if 0 < u < 1:
                p.setPen(QPen(_c(col, 0.8 * (1 - u)), 1 + 4 * (1 - u)))
                q = r * (1.0 + 2.4 * _ease(u))
                p.drawEllipse(QPointF(cx, cy), q, q)

    def _card(self, p, box, beat, into, col):
        g = QLinearGradient(box.topLeft(), box.bottomRight())
        g.setColorAt(0, _c(col, 0.24))
        g.setColorAt(1, _c(col, 0.06))
        shape = self._shape(box)
        p.fillPath(shape, _c(self.look["back"], 0.82))
        p.fillPath(shape, g)
        p.setPen(QPen(_c(col, 0.95), 1.5))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(shape)
        self._text(p, QRectF(box.left() + 18, box.top() + 10, box.width() - 130, 22), beat["title"].upper(), 12,
                   _c(self.look["pale"]), QFont.Weight.Bold, Qt.AlignmentFlag.AlignLeft, spacing=2)
        self._text(p, QRectF(box.right() - 120, box.top() + 8, 102, 26), beat["big"], 18, _c(col),
                   QFont.Weight.Bold, Qt.AlignmentFlag.AlignRight)
        p.save()
        p.setClipPath(shape)
        self._picture(p, QRectF(box.left() + 18, box.top() + 40, box.width() - 36, box.height() - 48), beat, into, col)
        p.restore()

    def _backdrop(self, p, w, h, clock, col):
        p.fillRect(self.rect(), _c(self.look["back"], 0.985))
        g = QRadialGradient(QPointF(w * 0.25, h * 0.42), max(w, h) * 0.6)
        g.setColorAt(0, _c(col, 0.20))
        g.setColorAt(1, _c(col, 0))
        p.fillRect(self.rect(), g)
        p.setPen(Qt.PenStyle.NoPen)
        for k in range(46):                   # slow motes, the same ones every frame
            x = (k * 173.3 + clock * (6 + k % 5 * 3)) % w
            y = (k * 97.7 - clock * (9 + k % 7 * 2)) % h
            p.setBrush(_c(col, 0.12 + 0.18 * (0.5 + 0.5 * math.sin(clock * 2 + k))))
            p.drawEllipse(QPointF(x, y), 1.3 + k % 3 * 0.5, 1.3 + k % 3 * 0.5)

    def _header(self, p, w, col):
        self._text(p, QRectF(26, 18, 300, 30), self.look["name"], 20, _c(col), QFont.Weight.Bold,
                   Qt.AlignmentFlag.AlignLeft, spacing=8)
        self._text(p, QRectF(26, 46, 300, 18), "YOUR UPDATE", 10, _c(self.look["pale"], 0.6), QFont.Weight.DemiBold,
                   Qt.AlignmentFlag.AlignLeft, spacing=3)
        close = QRectF(w - 112, 22, 86, 32)
        self._hot.append((close, ""))
        p.setPen(QPen(_c(col, 0.7), 1.3))
        p.setBrush(_c(col, 0.12))
        p.drawRoundedRect(close, 16, 16)
        self._text(p, close, "✕  Close", 12, _c(self.look["pale"]))

    def _halo(self, p, cx, cy, r, level, col):
        halo = QRadialGradient(QPointF(cx, cy), r * 2.0)
        halo.setColorAt(0, _c(col, 0.28 + 0.3 * level))
        halo.setColorAt(1, _c(col, 0))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(QPointF(cx, cy), r * 2.0, r * 2.0)

    def _core(self, p, cx, cy, r, clock, level, col, halo=True):
        if halo:
            self._halo(p, cx, cy, r, level, col)
        size = r * (1.0 + 0.10 * level)
        design = reactors.chosen(self.who)
        if design:
            reactors.paint(p, design, self.who, cx, cy, size * 0.82, clock, level)
        elif self.who == "jarvis":
            cores.jarvis_core(p, cx, cy, size * 0.86, clock)
        elif self.who == "ultron":
            cores.ultron_core(p, cx, cy, size * 0.82, clock, 1.0, 0.25 + 0.75 * level)
        elif self.who == "friday":
            cores.friday_core(p, cx, cy, size * 0.82, clock, 1.0, level)
        else:
            cores.ev_core(p, cx, cy, size * 0.82, clock, 1.0, level)
        if halo:
            self._bars(p, cx, cy, r, clock, level, col)

    def _bars(self, p, cx, cy, r, clock, level, col):
        bars = 41                             # the voice, drawn under the core
        wide = r * 2.6
        p.setPen(QPen(_c(col, 0.85), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        for k in range(bars):
            x = cx - wide / 2 + wide * k / (bars - 1)
            tall = 2 + 17 * level * abs(math.sin(clock * 9 + k * 0.7)) * math.sin(math.pi * (k + 0.5) / bars)
            p.drawLine(QPointF(x, cy + r * 1.25 - tall / 2), QPointF(x, cy + r * 1.25 + tall / 2))

    def _shape(self, box: QRectF) -> QPainterPath:
        path, kind, c = QPainterPath(), self.look["card"], 14.0
        if kind in ("cut", "shard"):
            path.moveTo(box.left() + c, box.top())
            path.lineTo(box.right() - (c * 2 if kind == "shard" else 0), box.top())
            path.lineTo(box.right(), box.top() + (c if kind == "shard" else 0))
            path.lineTo(box.right(), box.bottom() - c)
            path.lineTo(box.right() - c, box.bottom())
            path.lineTo(box.left() + (c * 2 if kind == "shard" else 0), box.bottom())
            path.lineTo(box.left(), box.bottom() - (c if kind == "shard" else 0))
            path.lineTo(box.left(), box.top() + c)
            path.closeSubpath()
        else:
            round_ = min(box.height() / 2, 30) if kind == "pill" else 9
            path.addRoundedRect(box, round_, round_)
        return path

    def _agenda(self, p, area: QRectF, now: int, into: float, col: str):
        """A card per thing: closed ones show the number, the current one opens with its picture."""
        rows = self.beats[1:]
        if not rows or now < 1:
            return
        shown = now                            # cards already reached
        closed_h, gap = 46.0, 9.0
        open_h = max(120.0, min(230.0, area.height() - (len(rows) - 1) * (closed_h + gap)))
        y = area.top()
        for k, beat in enumerate(rows[:shown], start=1):
            current = k == now
            high = closed_h + (open_h - closed_h) * (_ease(into / 0.4) if current else 0)
            slide = (1 - _ease(into / 0.35)) * 40 if current else 0
            box = QRectF(area.left() + slide, y, area.width() - slide, high)
            tint = col if current else self.look["accent"]
            if beat["kind"] == "attention":
                tint = self.look["warn"]
            g = QLinearGradient(box.topLeft(), box.bottomRight())
            g.setColorAt(0, _c(tint, 0.24 if current else 0.10))
            g.setColorAt(1, _c(tint, 0.05))
            shape = self._shape(box)
            p.fillPath(shape, g)
            p.setPen(QPen(_c(tint, 0.95 if current else 0.35), 1.6 if current else 1))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(shape)
            if self.look["card"] == "tab":
                p.fillRect(QRectF(box.left(), box.top() + 6, 4, box.height() - 12), _c(tint))
            self._text(p, QRectF(box.left() + 18, box.top() + 12, box.width() - 120, 22), beat["title"].upper(), 12,
                       _c(self.look["pale"], 1.0 if current else 0.75), QFont.Weight.Bold,
                       Qt.AlignmentFlag.AlignLeft, spacing=2)
            self._text(p, QRectF(box.right() - 110, box.top() + 10, 92, 26), beat["big"], 17, _c(tint),
                       QFont.Weight.Bold, Qt.AlignmentFlag.AlignRight)
            if current and high > 90:
                p.save()
                p.setClipPath(shape)
                self._picture(p, QRectF(box.left() + 18, box.top() + 48, box.width() - 36, high - 60), beat, into, tint)
                p.restore()
            y += high + gap

    def _picture(self, p, box: QRectF, beat: dict, into: float, col: str):
        grow = _ease((into - 0.15) / 1.1)
        if beat["kind"] == "pc":
            gauges = beat["gauges"]
            slot = box.width() / len(gauges)
            r = max(10.0, min(slot * 0.34, (box.height() - 26) / 2))
            for k, (name, value) in enumerate(gauges):
                c = QPointF(box.left() + slot * (k + 0.5), box.top() + r + 2)
                ring = QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(_c(col, 0.2), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawArc(ring, 225 * 16, -270 * 16)
                p.setPen(QPen(_c(col), 7, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawArc(ring, 225 * 16, int(-270 * 16 * value / 100 * grow))
                self._text(p, ring, f"{round(value * grow)}%", 14, _c(self.look["pale"]), QFont.Weight.Bold)
                self._text(p, QRectF(c.x() - slot / 2, c.y() + r - 4, slot, 18), name.upper(), 9,
                           _c(self.look["pale"], 0.7), spacing=1)
        elif beat["kind"] == "study":
            n = beat.get("stack", 0)
            if not n:
                self._text(p, box, "✓  nothing due", 16, _c(col), QFont.Weight.DemiBold)
                return
            wide = min(84.0, box.width() / 4)
            step = min(wide * 0.55, (box.width() - wide) / max(1, n - 1))
            for k in range(n):
                u = _ease((into - 0.2 - k * 0.07) / 0.35)
                card = QRectF(box.left() + k * step, box.top() + 14 + (1 - u) * 60, wide, min(box.height() - 30, 96))
                p.setPen(QPen(_c(col, u), 1.4))
                p.setBrush(_c(self.look["back"], u))
                p.drawRoundedRect(card, 8, 8)
                for line in range(3):
                    p.fillRect(QRectF(card.left() + 9, card.top() + 14 + line * 13, card.width() - 18 - line * 9, 4),
                               _c(col, 0.6 * u))
        else:
            rows = beat.get("rows") or []
            actions = beat.get("actions") or []
            room = box.height() - (40 if actions else 0)
            y = box.top()
            fm = QFontMetrics(px_font(12))
            for k, row in enumerate(rows):
                if y + 22 > box.top() + room:
                    break
                u = _ease((into - 0.2 - k * 0.2) / 0.3)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(_c(col, u))
                p.drawEllipse(QPointF(box.left() + 5, y + 10), 3.5, 3.5)
                text = fm.elidedText(str(row), Qt.TextElideMode.ElideRight, int(box.width() - 22))
                self._text(p, QRectF(box.left() + 18 + (1 - u) * 20, y, box.width() - 18, 20), text, 12,
                           _c(self.look["pale"], u), align=Qt.AlignmentFlag.AlignLeft)
                y += 24
            x = box.left()
            for k, (label, sentence) in enumerate(actions):
                wide = QFontMetrics(px_font(12, QFont.Weight.Bold)).horizontalAdvance(label) + 34
                button = QRectF(x, box.bottom() - 36, wide, 32)
                p.setPen(QPen(_c(col), 1.4))
                p.setBrush(_c(col, 0.95 if k == 0 else 0.10))
                p.drawRoundedRect(button, 16, 16)
                self._text(p, button, label, 12, _c(self.look["back"] if k == 0 else self.look["pale"]),
                           QFont.Weight.Bold)
                self._hot.append((button, sentence))
                x += wide + 10

    def _caption(self, p, box: QRectF, line: str, progress: float, col: str):
        """The words, centred, lighting up as they are said; numbers stay in the accent colour."""
        size = 19 if len(line) < 90 else 16
        font = px_font(size, QFont.Weight.DemiBold)
        fm = QFontMetrics(font)
        words, rows, row = line.split(), [], []
        for word in words:
            if row and fm.horizontalAdvance(" ".join(row + [word])) > box.width():
                rows.append(row)
                row = []
            row.append(word)
        rows.append(row)
        said = progress * len(words) + 0.5
        p.setFont(font)
        k, y = 0, box.top() + fm.ascent() + max(0, (box.height() - len(rows) * fm.height()) / 2)
        for row in rows:
            x = box.center().x() - fm.horizontalAdvance(" ".join(row)) / 2
            for word in row:
                number = any(ch.isdigit() for ch in word)
                lit = max(0.0, min(1.0, said - k))
                p.setPen(_c(col if number else self.look["pale"], 0.25 + 0.75 * lit))
                p.drawText(QPointF(x, y), word)
                x += fm.horizontalAdvance(word + " ")
                k += 1
            y += fm.height()

    def _text(self, p, rect, text, size, colour, weight=QFont.Weight.Normal,
              align=Qt.AlignmentFlag.AlignHCenter, spacing=0):
        p.setFont(px_font(size, weight, spacing=spacing))
        p.setPen(colour)
        p.drawText(rect, align | Qt.AlignmentFlag.AlignVCenter, str(text))
