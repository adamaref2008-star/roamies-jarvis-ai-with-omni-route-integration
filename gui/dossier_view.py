"""gui/dossier_view.py — "what do we know about …?", on screen.

The orb listens as a ring, thinks as a globe, then glides into the corner while cards draw themselves
in: a number that counts up, text that types itself, pictures, a silent clip. Whatever is being spoken
about comes forward and lights up; the rest steps back. It happens over the window you are already in,
in the colours of whoever is on. Qt thread only, apart from the speaking thread it gets from RundownView.
"""
from __future__ import annotations

import math
import os
import random
import threading
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import (QColor, QFont, QFontMetrics, QImage, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
                         QRadialGradient)
from PyQt6.QtWidgets import QWidget

from core import dossier, rundown
from gui.orb import Orb
from gui.rundown_view import LOOKS, RundownView, _c, _ease
from gui.style import px_font

# where each card lives: x, y, width, height as shares of the window
SLOTS = {"file": (.030, .085, .185, .180), "number": (.030, .310, .185, .190), "hero": (.235, .085, .300, .460),
         "c0": (.555, .105, .200, .310), "c1": (.775, .085, .195, .345), "c2": (.775, .465, .195, .330),
         "c3": (.555, .455, .200, .350), "c4": (.030, .540, .185, .290), "clip": (.285, .590, .215, .230)}
ORDER = ("number", "hero", "c0", "c1", "clip", "c2", "c3", "c4", "file")
# JARVIS gets the deep navy and electric blue of a night screen here
NIGHT = {"jarvis": {"accent": "#38c6ff", "back": "#060d24", "orb": "#2f84ff"}}
FORWARD = {"hero": 1.04, "file": 1.0, "number": 1.28, "clip": 1.0}         # how much larger while spoken about
SHARP = 1.36                                                  # cards are kept at this size, so growing stays crisp


class Spring:
    """Moves towards a target and settles without a jerk or an overshoot."""
    __slots__ = ("x", "v")

    def __init__(self, x: float = 0.0):
        self.x, self.v = x, 0.0

    def to(self, target: float, dt: float, speed: float = 9.0) -> float:
        gap = self.x - target
        pull = (self.v + speed * gap) * dt
        fade = math.exp(-speed * dt)
        self.x, self.v = target + (gap + pull) * fade, (self.v - speed * pull) * fade
        return self.x


class Card:
    def __init__(self, key: str, tag: str, title: str, text: str, number: str = ""):
        self.key, self.tag, self.title, self.text, self.number = key, tag.upper(), title, text, number
        self.born = None                      # when it starts drawing itself in
        self.fwd, self.lit = Spring(), Spring(0.75)
        self.pic: QPixmap | None = None
        self.pic_at = None
        self.kept: dict = {}

    def typed_by(self) -> float:
        return 0.35 + len(self.title) / 42 + len(self.text) / 62


class DossierView(RundownView):
    _loaded = pyqtSignal(object)              # a picture, read off the screen's thread

    def __init__(self, parent: QWidget, who: str, player=None, hud=None):
        QWidget.__init__(self, parent)
        self.who = who if who in LOOKS else "jarvis"
        self.look, self.player, self.hud = {**LOOKS[self.who], **NIGHT.get(self.who, {})}, player, hud
        self.orb = Orb(self.look.get("orb", self.look["accent"]), self.look["pale"])
        self.state, self.question, self.data = "rest", "", None
        self.cards: dict[str, Card] = {}
        self.beats, self.lengths, self.reader = [], [], None
        self._loud = self._pos = self._done_at = self._go = None
        self._smooth, self._live_silent, self.note = 0.08, False, ""
        self._stop, self._talker = threading.Event(), None
        self.fixed_t, self.inline, self._leaving = None, True, None
        self._born = self._last = self._news = time.monotonic()
        self._gone: list = []                 # cards of the last question, on their way out
        self._hot: list = []
        self._back = None
        self._corner, self._show = Spring(), Spring()
        self._tall = Spring(1.0)              # the main picture fills the space until a clip needs it
        self._player = self._sink = None
        self._clip_at = 0.0
        rng = random.Random(5)
        self._dust = [(rng.random(), rng.random(), rng.uniform(0.5, 1.5), rng.uniform(0, 6.3)) for _ in range(46)]
        self._loaded.connect(self._picture)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.setGeometry(parent.rect())
        self.show()
        self.raise_()
        self.setFocus()
        self._tmr = QTimer(self)
        self._tmr.setTimerType(Qt.TimerType.PreciseTimer)
        self._tmr.timeout.connect(self._tick)
        self._tmr.start(16)

    # ── what happens, step by step ───────────────────────────────────────────
    def feed(self, msg: dict) -> None:
        now = self._news = time.monotonic()
        if "close" in msg or "unlisten" in msg:
            if "close" in msg or self.state == "listen":
                self.close_view()
            return
        if "listen" in msg and self._leaving is None and (
                self.state == "think" or self.data is not None and self._done_at is None):
            return                            # the microphone is shut while we read: these are late words of the same question
        if self._leaving is not None:
            if not ({"listen", "think", "show"} & msg.keys()):
                return
            self._leaving = None              # asked again while it was going away
        if "listen" in msg:
            if self.state != "listen":
                self._clear(now)
            self.state, self.question = "listen", msg["listen"]
        elif "think" in msg:
            if self.state != "listen":
                self._clear(now)
            self.state, self.question = "think", msg["think"]
        elif "show" in msg:
            self._clear(now)
            self._open(msg["show"], now)
        elif self.data is not None and msg.get("of") == self.data["id"]:
            if "picture" in msg:
                threading.Thread(target=self._read, args=(msg,), daemon=True, name="picture").start()
            elif "clip" in msg:
                self._start_clip(msg, now)

    def _clear(self, now: float) -> None:
        self._stop.set()
        self._end_clip()
        self._gone = [(c, now + i * 0.03) for i, c in enumerate(self.cards.values()) if c.born is not None and c.born < now]
        self.cards, self.data, self._pos, self._done_at = {}, None, None, None

    def _open(self, data: dict, now: float) -> None:
        self.data, self.question, self.state = data, data["question"], "speak"
        made = {"hero": Card("hero", data["title"], data["title"], data["intro"]["text"])}
        if data["number"]:
            made["number"] = Card("number", "On record", "", data["number"]["text"], data["number"]["value"])
        for i, c in enumerate(data["cards"]):
            made[f"c{i}"] = Card(f"c{i}", c["tag"] or c["title"], c["title"], c["text"])
        self.cards = {k: made[k] for k in ORDER if k in made}
        for n, card in enumerate(self.cards.values()):
            card.born = now + 0.55 + n * 0.34
        self._talker = threading.Thread(target=self._talk, args=(self._talker, data), daemon=True, name="dossier-say")
        self._talker.start()

    def _talk(self, before, data: dict) -> None:
        """Waits for the last reading to end, then reads this one (RundownView._speak)."""
        from core import readaloud
        if before is not None:
            before.join(6)
        if self.data is not data:
            return                            # already asked something else
        self._stop = stop = threading.Event()
        self.beats = dossier.beats(data)
        self.lengths = [rundown.seconds_for(b["say"]) for b in self.beats]
        self._pos = self._done_at = self._loud = None
        self._live_silent, self.note = False, ""
        self.reader = readaloud.Reader(self.who, [b["say"] for b in self.beats], stop, self._log)
        self.reader.start()
        self._speak()
        dossier.end(data.get("topic", ""))

    def _read(self, msg: dict) -> None:
        img = QImage(msg["path"])
        try:
            os.unlink(msg["path"])
        except OSError:
            pass
        if not img.isNull():
            if max(img.width(), img.height()) > 1100:
                img = img.scaled(1100, 1100, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            try:
                self._loaded.emit({**msg, "img": img})
            except RuntimeError:
                pass                          # the scene was closed meanwhile

    def _picture(self, msg: dict) -> None:
        card = self.cards.get(msg["picture"])
        if card is None or self.data is None or msg["of"] != self.data["id"]:
            return
        now = time.monotonic()
        card.pic, card.pic_at = QPixmap.fromImage(msg["img"]), max(now, (card.born or now) + 0.5)
        if card.key == "hero" and "file" not in self.cards:   # the picture takes the card; its words move beside it
            words = Card("file", "File", card.title, card.text)
            words.born = card.pic_at + 0.15
            self.cards["file"] = words

    def _start_clip(self, msg: dict, now: float) -> None:
        try:
            from PyQt6.QtMultimedia import QMediaPlayer, QVideoSink
            self._end_clip()
            self._sink = QVideoSink(self)
            self._sink.videoFrameChanged.connect(self._frame)
            self._player = QMediaPlayer(self)                 # no audio output: it never talks over anyone
            self._player.setVideoSink(self._sink)
            self._player.setLoops(QMediaPlayer.Loops.Infinite)
            self._player.durationChanged.connect(lambda d, pl=self._player: d > 40_000 and pl.setPosition(d // 5))
            self._player.setSource(QUrl(msg["clip"]))
            self._player.play()
            self._clip_title = msg.get("title") or "Clip"
        except Exception as e:
            print(f"[Dossier] clip: {e}")

    def _frame(self, frame) -> None:
        now = time.monotonic()
        if now - self._clip_at < 0.066 or self._leaving is not None:      # 15 a second is plenty at this size
            return
        self._clip_at = now
        img = frame.toImage()
        if img.isNull() or self.data is None:
            return
        card = self.cards.get("clip")
        if card is None:                      # the card appears once there is something in it
            card = self.cards["clip"] = Card("clip", self._clip_title, "", "")
            card.born = max(now, max(c.born for c in self.cards.values() if c.key != "clip" and c.born) + 0.2)
            card.pic_at = card.born + 0.35
        card.pic = QPixmap.fromImage(img.scaledToWidth(min(640, img.width()), Qt.TransformationMode.FastTransformation))

    def _end_clip(self) -> None:
        if self._player is not None:
            self._player.stop()
            self._player.deleteLater()
            self._sink.deleteLater()
            self._player = self._sink = None

    # ── time ─────────────────────────────────────────────────────────────────
    def _tick(self) -> None:
        now = time.monotonic()
        if self.geometry() != self.parentWidget().rect():
            self.setGeometry(self.parentWidget().rect())
        if self._leaving is not None:
            if now - self._leaving > 0.95:
                self._finish()
                return
        elif self.state == "listen" and now - self._news > 14 or self.state == "think" and now - self._news > 45:
            self.close_view()                 # nothing came of it
        elif self._done_at is not None and now - self._done_at > 75:
            self.close_view()                 # long enough to look round and answer
        self.update()

    def close_view(self, now: bool = False) -> None:
        self._stop.set()
        if self.data is not None:
            dossier.end(self.data.get("topic", ""))
        self._end_clip()
        if now or not self.isVisible():
            self._finish()
        elif self._leaving is None:
            self._leaving, self._hot = time.monotonic(), []
            self._solid(False)

    def _solid(self, on: bool) -> None:
        """Once the scene covers everything, nothing under it is drawn any more."""
        if self.testAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent) != on:
            self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent, on)

    def _finish(self) -> None:
        if not self._tmr.isActive():
            return
        self._tmr.stop()
        self.hide()
        self.closed.emit()
        self.deleteLater()

    # ── drawing ──────────────────────────────────────────────────────────────
    def paintEvent(self, _):
        now = time.monotonic()
        dt, self._last = min(0.05, now - self._last), now
        p = QPainter(self)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        w, h = self.width(), self.height()
        u = max(0.62, min(1.9, min(w / 1600, h / 900)))       # sizes follow the window
        leaving = self._leaving is not None
        veil = self._show.to(0.0 if leaving and now - self._leaving > 0.25 else 1.0, dt, 9 if leaving else 7)
        if not leaving and veil > 0.996:
            self._solid(True)
            veil = 1.0
        p.setOpacity(veil)
        self._backdrop_to(p, w, h)
        p.setOpacity(1.0)
        self._specks(p, w, h, now, veil)

        i, into = self.at_now() if self._pos is not None and self.beats else (-1, 0.0)
        talking = i >= 0 and self._done_at is None
        focus = self.beats[i]["card"] if talking and i < len(self.beats) else ""
        level = self._level(i, into) if talking else self._rest_level(now)

        for card, at in list(self._gone):                     # the last question's cards fall away
            k = _ease((now - at) / 0.35)
            if k >= 1:
                self._gone.remove((card, at))
            else:
                self._card(p, card, w, h, u, now, dt, "", 1 - k)
        self._tall.to(0.0 if "clip" in self.cards else 1.0, dt, 6.0)
        out = 1 - _ease((now - self._leaving) / 0.4) if leaving else 1.0
        if out > 0:
            drawn = sorted(self.cards.values(), key=lambda c: c.fwd.x)     # whatever is forward goes on top
            for card in drawn:
                if card.born is not None and now >= card.born:
                    self._card(p, card, w, h, u, now, dt, focus, out)

        # the orb: where the reactor was, then the middle, then the corner
        corner = self._corner.to(1.0 if self.data is not None and not leaving else 0.0, dt, 5.2)
        gx, gy, gr = self._home(w, h)
        mx, my, mr = w / 2, h * 0.43, h * 0.165
        x, y, r = (gx + (mx - gx) * veil, gy + (my - gy) * veil, gr + (mr - gr) * veil)
        cx, cy, cr = w * 0.935, h * 0.885, h * 0.052
        bow = math.sin(math.pi * min(1, max(0, corner))) * h * 0.05       # it swings there, it isn't dragged
        x, y, r = x + (cx - x) * corner, y + (cy - y) * corner - bow, r + (cr - r) * corner
        self.orb.step(dt, "rest" if leaving else
                      ("speak" if talking else "think" if self._pos is None else "rest") if self.state == "speak" else self.state)
        self.orb.paint(p, x, y, r, level, min(1.0, veil * 1.4))
        self._words(p, w, h, u, i, into, talking, corner, veil * out)
        self._buttons(p, w, u, veil * out if not leaving else 0)

    def _home(self, w, h):
        try:
            cx, cy, r = self.hud.core_geometry()
            at = self.hud.mapTo(self.parentWidget(), self.hud.rect().topLeft())
            return at.x() + cx, at.y() + cy, r * 0.8
        except Exception:
            return w / 2, h * 0.43, h * 0.2

    def _rest_level(self, now: float) -> float:
        want = 0.35 + 0.35 * abs(math.sin(now * 5.3) * math.sin(now * 2.1)) if self.state == "listen" and now - self._news < 1.2 else 0.05
        self._smooth += (want - self._smooth) * 0.12
        return self._smooth

    def _backdrop_to(self, p, w, h) -> None:
        if self._back is None or (self._back.width(), self._back.height()) != (w, h):
            self._back = QPixmap(w, h)
            base = QColor(self.look["back"])
            self._back.fill(base.darker(190))
            q = QPainter(self._back)
            for x, y, r, a in ((.5, .42, .62, .34), (.94, .92, .60, .46), (.08, .5, .5, .20)):
                g = QRadialGradient(QPointF(w * x, h * y), w * r)
                glow = QColor(self.look.get("orb", self.look["accent"])).darker(300)
                glow.setAlphaF(a)
                g.setColorAt(0, glow)
                glow.setAlphaF(0)
                g.setColorAt(1, glow)
                q.fillRect(0, 0, w, h, g)
            q.end()
        p.drawPixmap(0, 0, self._back)

    def _specks(self, p, w, h, now, a) -> None:
        p.setPen(Qt.PenStyle.NoPen)
        for x, y, size, ph in self._dust:
            p.setBrush(_c(self.look["pale"], a * (0.16 + 0.34 * (0.5 + 0.5 * math.sin(now * 0.9 + ph)))))
            p.drawEllipse(QPointF((x + now * 0.0011 * size) % 1 * w, (y + math.sin(now * 0.12 + ph) * 0.012) * h), size, size)

    # ── one card ─────────────────────────────────────────────────────────────
    def _card(self, p, card: Card, w, h, u, now, dt, focus: str, fade: float) -> None:
        mine = focus == card.key or (focus == "hero" and card.key == "file")
        fwd = card.fwd.to(1.0 if mine else 0.0, dt, 8.0)
        lit = card.lit.to(1.0 if mine or not focus else 0.40, dt, 7.0)
        age = now - card.born
        come = _ease(age / 0.55)
        x, y, cw, ch = (v * s for v, s in zip(SLOTS[card.key], (w, h, w, h)))
        if card.key == "hero":
            ch += h * 0.27 * self._tall.x
        big = 1 + (FORWARD.get(card.key, 1.34) - 1) * fwd
        k = big * (0.90 + 0.10 * come) * (0.94 + 0.06 * fade)
        fw, fh = cw * k, ch * k
        fx = max(w * 0.012, min(w * 0.988 - fw, x + cw / 2 - fw / 2))
        fy = max(h * 0.055, min(h * 0.822 - fh, y + ch / 2 - fh / 2 - (1 - fade) * h * 0.02))
        box, a = QRectF(fx, fy, fw, fh), come * fade
        accent = self.look["accent"]

        if fwd > 0.02:                                        # light spilling out from behind it
            p.setBrush(Qt.BrushStyle.NoBrush)
            for n in range(1, 6):
                p.setPen(QPen(_c(accent, 0.085 * fwd * a * (6 - n) / 5), n * 4 * u))
                p.drawRoundedRect(box, 3, 3)
        moving = card.key == "hero" and 0.002 < self._tall.x < 0.998
        still = age > card.typed_by() + 1.4 and card.key != "clip" and not moving and (card.pic_at is None or now - card.pic_at > 0.9)
        p.setOpacity(a)
        if still:
            ratio = self.devicePixelRatioF()
            rest = abs(k - 1) < 0.0005
            big = ratio if rest else SHARP * ratio
            key = (int(cw * big), int(ch * big), card.pic is not None)
            if card.kept.get(rest, (None,))[0] != key:
                made = QPixmap(key[0], key[1])
                made.fill(Qt.GlobalColor.transparent)
                card.kept[rest] = key, made
                q = QPainter(made)
                q.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
                q.scale(key[0] / cw, key[1] / ch)
                self._inside(q, card, cw, ch, u, now)
                q.end()
            made = card.kept[rest][1]
            if rest and ratio == 1:
                p.drawPixmap(round(fx), round(fy), made)      # dot for dot: no scaling at all
            else:
                p.drawPixmap(box, made, QRectF(made.rect()))
        else:
            p.save()
            p.translate(box.topLeft())
            p.scale(k, k)
            self._inside(p, card, cw, ch, u, now)
            p.restore()
        p.setOpacity(1.0)
        if lit < 0.995:                                       # stepped back: a veil, so nothing shows through it
            p.fillRect(box, _c(QColor(self.look["back"]).darker(190).name(), (1 - lit) * a))

        # the frame draws itself round the card, then the name tab lights up
        edge = QColor(accent)
        edge.setAlphaF(a * (0.30 + 0.45 * lit + 0.25 * fwd))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(edge, (1.0 + 1.1 * fwd) * u))
        run = _ease(age / 0.7)
        if run < 1:
            path = QPainterPath(box.topLeft())
            for a1, b1, span in ((box.topLeft(), box.topRight(), (0, .3)), (box.topRight(), box.bottomRight(), (.3, .5)),
                                 (box.bottomRight(), box.bottomLeft(), (.5, .8)), (box.bottomLeft(), box.topLeft(), (.8, 1))):
                s = max(0.0, min(1.0, (run - span[0]) / (span[1] - span[0])))
                if s > 0:
                    path.lineTo(a1 + (b1 - a1) * s)
            p.drawPath(path)
        else:
            p.drawRect(box)
        font = px_font(max(8, 10 * u), QFont.Weight.Bold, spacing=0.8)
        fm = QFontMetrics(font)
        name = fm.elidedText(card.tag, Qt.TextElideMode.ElideRight, int(fw * 0.9))
        tab = QRectF(fx, fy - 16 * u, (fm.horizontalAdvance(name) + 13 * u) * _ease(age / 0.4), 16 * u)
        p.fillRect(tab, _c(accent, a * (0.35 + 0.5 * lit)))
        p.setFont(font)
        p.setPen(_c(QColor(self.look["back"]).darker(150).name(), a))
        p.setClipRect(tab)
        p.drawText(tab.adjusted(6 * u, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, name)
        p.setClipping(False)

    def _inside(self, p, card: Card, w, h, u, now) -> None:
        """The card's own picture and words, at its normal size."""
        age, look = now - card.born, self.look
        fill = QLinearGradient(0, 0, 0, h)
        top, low = QColor(look.get("orb", look["accent"])).darker(470), QColor(look["back"])
        for at, c in ((0, low), (1, top)):
            c.setAlphaF(0.93)
            fill.setColorAt(at, c)
        p.fillRect(QRectF(0, 0, w, h), fill)
        pad, area = 11 * u, QRectF(0, 0, w, h)
        if card.pic is not None and now >= card.pic_at:
            tall = card.pic.height() > card.pic.width() * 1.05
            if card.key in ("hero", "clip"):
                spot = QRectF(area)
            elif tall:
                spot = QRectF(w * 0.56, 0, w * 0.44, h)
                area = QRectF(0, 0, w * 0.56, h)
            else:
                spot = QRectF(pad, h * 0.44, w - pad * 2, h * 0.56 - pad)
                area = QRectF(0, 0, w, h * 0.44)
            k = _ease((now - card.pic_at) / 0.8)
            before = p.opacity()
            p.setOpacity(before * k)
            p.drawPixmap(spot, card.pic, self._cover(card.pic, spot, 1.0 + 0.06 * (1 - k)))
            p.setOpacity(before)
            if card.key in ("hero", "clip"):
                return
        x, room, y = pad, area.width() - pad * 2, pad
        ink = _c(look["pale"])
        if card.number:
            font = px_font(38 * u, QFont.Weight.Black, spacing=1)
            p.setFont(font)
            p.setPen(ink)
            p.drawText(QRectF(x, y, room, 46 * u), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self._counted(card.number, age))
            y += 52 * u
        left = max(0, int((age - 0.35) * 42))
        if card.title:
            y += self._type(p, card.title.upper(), px_font(17 * u, QFont.Weight.Bold, spacing=0.4), x, y, room, left, ink, area.bottom())
            y += 4 * u
            left = max(0, int((age - 0.35 - len(card.title) / 42) * 62))
        self._type(p, card.text, px_font(14.5 * u, QFont.Weight.Medium), x, y, room, left, _c(look["pale"], 0.86), area.bottom() - pad * 0.5)

    @staticmethod
    def _cover(pic: QPixmap, spot: QRectF, zoom: float) -> QRectF:
        """The part of the picture that fills the space; tall ones keep their top, where faces are."""
        k = max(spot.width() / pic.width(), spot.height() / pic.height()) * zoom
        w, h = spot.width() / k, spot.height() / k
        return QRectF((pic.width() - w) / 2, (pic.height() - h) * 0.28, w, h)

    @staticmethod
    def _counted(text: str, age: float) -> str:
        """Its digits run up to the real number, leaving commas and signs where they are."""
        digits = "".join(c for c in text if c.isdigit())
        k = max(0.0, min(1.0, (age - 0.15) / 1.5))
        if k >= 1 or not digits:
            return text
        now = iter(str(int(int(digits) * (1 - (1 - k) ** 4))).zfill(len(digits)))
        return "".join(next(now) if c.isdigit() else c for c in text)

    @staticmethod
    def _type(p, text, font, x, y, room, shown, ink, floor) -> float:
        """Wrapped text appearing letter by letter; the lines never jump while it types. Returns its height."""
        fm = QFontMetrics(font)
        rows, row = [], ""
        for word in text.split():
            trial = f"{row} {word}".strip()
            if row and fm.horizontalAdvance(trial) > room:
                rows.append(row)
                row = word
            else:
                row = trial
        rows.append(row)
        step = fm.height() * 1.08
        fit = max(1, int((floor - y) / step))
        if len(rows) > fit:
            rows = rows[:fit]
            rows[-1] = fm.elidedText(rows[-1] + " …", Qt.TextElideMode.ElideRight, int(room))
        p.setFont(font)
        p.setPen(ink)
        for n, line in enumerate(rows):
            if shown <= 0:
                break
            p.drawText(QPointF(x, y + n * step + fm.ascent()), line[:shown] + ("▏" if shown < len(line) else ""))
            shown -= len(line) + 1
        return len(rows) * step

    # ── the words along the bottom ───────────────────────────────────────────
    def _words(self, p, w, h, u, i, into, talking, corner, a) -> None:
        if a <= 0.01:
            return
        if i < 0 or not self.beats:
            name, line, shown = "YOU", self.question, 1.0
        else:
            i = min(i, len(self.beats) - 1)
            name, line = self.look["name"], self.beats[i]["say"]
            shown = into / max(0.1, self.lengths[i] - 0.25) if talking else 1.0
        y = h * (0.745 + 0.165 * corner)
        font, small = px_font(17 * u, QFont.Weight.DemiBold), px_font(max(8, 10 * u), QFont.Weight.Bold, spacing=1.5)
        fm, fs = QFontMetrics(font), QFontMetrics(small)
        chip = fs.horizontalAdvance(name) + 16 * u
        room = w * 0.66
        rows, row = [], ""
        for word in line.split():
            trial = f"{row} {word}".strip()
            if row and fm.horizontalAdvance(trial) > room:
                rows.append(row)
                row = word
            else:
                row = trial
        rows.append(row)
        rows, count = rows[-3:], len(line.split())
        x0 = w / 2 - (max(fm.horizontalAdvance(r) for r in rows) + chip + 10 * u) / 2
        y -= (len(rows) - 1) * fm.height() * 0.5
        p.setFont(small)
        p.setPen(QPen(_c(self.look["accent"], a), 1.1 * u))
        p.setBrush(_c(self.look["accent"], 0.10 * a))
        tab = QRectF(x0, y + (fm.height() - 18 * u) / 2, chip, 18 * u)
        p.drawRoundedRect(tab, 2, 2)
        p.drawText(tab, Qt.AlignmentFlag.AlignCenter, name)
        p.setFont(font)
        said, n = shown * count, 0
        for r in rows:                                        # each word fades in as it is said
            x = x0 + chip + 10 * u
            for word in r.split():
                k = max(0.0, min(1.0, said - n + 0.6))
                if k > 0:
                    p.setPen(_c(self.look["pale"], a * k))
                    p.drawText(QPointF(x, y + fm.ascent()), word)
                x += fm.horizontalAdvance(word + " ")
                n += 1
            y += fm.height()
        if self.state in ("listen", "think") and corner < 0.3:
            p.setFont(small)
            p.setPen(_c(self.look["accent"], a * (0.55 + 0.45 * math.sin(time.monotonic() * 4))))
            p.drawText(QRectF(0, y + 8 * u, w, 18 * u), Qt.AlignmentFlag.AlignCenter,
                       "LISTENING" if self.state == "listen" else "LOOKING INTO IT")
        if self.note:
            p.setFont(px_font(10 * u))
            p.setPen(_c(self.look["pale"], 0.5 * a))
            p.drawText(QRectF(0, h - 22 * u, w, 16 * u), Qt.AlignmentFlag.AlignCenter, self.note)

    def _buttons(self, p, w, u, a) -> None:
        self._hot = []
        if a <= 0.05:
            return
        font = px_font(max(8, 10 * u), QFont.Weight.Bold, spacing=1)
        fm, x = QFontMetrics(font), w - 18 * u
        p.setFont(font)
        for name in ("CLEAR SCREEN", "ESC"):
            box = QRectF(x - fm.horizontalAdvance(name) - 16 * u, 12 * u, fm.horizontalAdvance(name) + 16 * u, 20 * u)
            p.setPen(QPen(_c(self.look["accent"], 0.6 * a), 1))
            p.setBrush(_c(self.look["back"], 0.6 * a))
            p.drawRect(box)
            p.setPen(_c(self.look["pale"], 0.85 * a))
            p.drawText(box, Qt.AlignmentFlag.AlignCenter, name)
            self._hot.append((box, ""))
            x = box.left() - 7 * u
