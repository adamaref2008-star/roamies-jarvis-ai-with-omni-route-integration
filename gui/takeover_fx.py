"""gui/takeover_fx.py — Ultron seizing whoever is on (JARVIS, Friday or EV), and them taking
themselves back.

A full-window overlay that plays over a snapshot of whatever is on screen:

  takeover  (JARVIS → Ultron, TAKEOVER_SWITCH_AT s until the switch, ~4.8 s in all)
      interference   their screen tears: shifted slices, a colour split,
                     flicker, "UNAUTHORISED ACCESS — CORE OVERRIDE"
      corruption     red veins crawl out from the centre, red code rains, the
                     name is rewritten letter by letter, their name → U.L.T.R.O.N
      blackout       two red eyes open in the dark — the switch happens here —
                     and Ultron's interface fades in

  restore   (Ultron → JARVIS, RESTORE_SWITCH_AT s until the switch, ~4.3 s in all)
      resistance     Ultron's screen tears red: "JARVIS PROTOCOL — RECLAIMING CORE"
      purge          a blue wave spreads from the centre wiping the red away
      flash          blue-white — the switch — and JARVIS fades back in

The identity switch itself is done by plugins/ultron_takeover.py on a timer
set to the same moment; this file only draws. Qt thread only.
"""
from __future__ import annotations

import math
import random
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (QBrush, QColor, QFont, QFontMetrics, QPainter, QPainterPath, QPen,
                         QPixmap, QRadialGradient)
from PyQt6.QtWidgets import QWidget

from gui.style import px_font

TAKEOVER_SWITCH_AT = 4.0
TAKEOVER_TOTAL = 4.8
RESTORE_SWITCH_AT = 3.5
RESTORE_TOTAL = 4.3

RED = QColor("#ff1f35")
HOT = QColor("#ff5a6e")
BLUE = QColor("#2fb8ff")
ICE = QColor("#d8f4ff")


def _a(c: QColor, a: float) -> QColor:
    c = QColor(c)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


# who can be taken over: spelled out, written small, their colour and its pale version
WHO = {"jarvis": ("J.A.R.V.I.S", "JARVIS", "#2fb8ff", "#d8f4ff"),
       "friday": ("F.R.I.D.A.Y", "FRIDAY", "#ffa22e", "#fff0d0"),
       "nova": ("E.V", "EV", "#e45cff", "#f8deff")}


def _ease(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


class TakeoverFX(QWidget):
    finished = pyqtSignal()

    def __init__(self, parent: QWidget, kind: str, snapshot: QPixmap | None = None, who: str = "jarvis"):
        """kind: "takeover" or "restore". who: the one being taken over, or coming back."""
        super().__init__(parent)
        self.kind = "restore" if kind == "restore" else "takeover"
        self.dotted, self.plain, main, pale = WHO.get(who, WHO["jarvis"])
        self.main, self.pale = QColor(main), QColor(pale)
        self.fixed_t = None                              # tests pin the clock
        self.snap = snapshot
        self.total = RESTORE_TOTAL if self.kind == "restore" else TAKEOVER_TOTAL
        self.switch_at = RESTORE_SWITCH_AT if self.kind == "restore" else TAKEOVER_SWITCH_AT
        self.rng = random.Random(58)
        self.t0 = time.time()
        self._slices: list = []
        self._slice_t = 0.0
        self._veins = self._grow_veins()
        self._rain = [(self.rng.random(), self.rng.uniform(0.3, 1.0), self.rng.random()) for _ in range(70)]
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)   # nothing clicks through mid-takeover
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._tick)

    # ── life ─────────────────────────────────────────────────────────────────
    def start(self):
        p = self.parentWidget()
        if p is not None:
            self.setGeometry(p.rect())
        self.t0 = time.time()
        self.show()
        self.raise_()
        self._tmr.start(16)

    def _tick(self):
        if time.time() - self.t0 >= self.total:
            self._tmr.stop()
            self.hide()
            self.finished.emit()
            self.deleteLater()
            return
        self.update()

    # ── procedural bits ──────────────────────────────────────────────────────
    def _grow_veins(self):
        """Branching crack lines from the centre, in unit space (-1..1)."""
        out = []
        for k in range(14):
            ang = k / 14 * math.tau + self.rng.uniform(-0.2, 0.2)
            pts = [(0.0, 0.0)]
            x = y = 0.0
            a = ang
            for _ in range(26):
                a += self.rng.uniform(-0.45, 0.45)
                step = self.rng.uniform(0.04, 0.07)
                x += math.cos(a) * step
                y += math.sin(a) * step * 0.75
                pts.append((x, y))
                if self.rng.random() < 0.12:            # a branch
                    bx, by, ba = x, y, a + self.rng.choice((-1, 1)) * 0.9
                    br = [(bx, by)]
                    for _ in range(8):
                        ba += self.rng.uniform(-0.4, 0.4)
                        bx += math.cos(ba) * 0.04
                        by += math.sin(ba) * 0.03
                        br.append((bx, by))
                    out.append(br)
            out.append(pts)
        return out

    def _glitched_snapshot(self, p: QPainter, W: int, H: int, amount: float, tint: QColor):
        """The screen as it was, torn into shifting slices with a colour split."""
        if self.snap is None:
            p.fillRect(0, 0, W, H, QColor(0, 0, 0))
            return
        sw, sh = self.snap.width(), self.snap.height()
        kx, ky = sw / max(1, W), sh / max(1, H)
        now = time.time()
        if now - self._slice_t > 0.06:                  # new tear pattern ~16× a second
            self._slice_t = now
            self._slices = []
            y = 0
            while y < H:
                h = self.rng.randint(6, 60)
                off = self.rng.gauss(0, 1) * 60 * amount if self.rng.random() < 0.55 * amount + 0.05 else 0
                self._slices.append((y, h, off))
                y += h
        for y, h, off in self._slices:
            src = QRectF(0, y * ky, sw, h * ky)
            p.drawPixmap(QRectF(off, y, W, h), self.snap, src)
        if amount > 0.05:                               # colour split: two tinted ghosts
            p.setOpacity(0.28 * amount)
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_Screen)
            p.drawPixmap(QRectF(8 * amount, 0, W, H), self.snap, QRectF(0, 0, sw, sh))
            p.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceOver)
            p.setOpacity(1.0)
            p.fillRect(0, 0, W, H, _a(tint, 0.10 + 0.18 * amount))
        # scanlines and flicker
        p.setPen(QPen(QColor(0, 0, 0, int(60 * amount)), 1))
        for yy in range(0, H, 3):
            p.drawLine(0, yy, W, yy)
        if self.rng.random() < 0.18 * amount:
            p.fillRect(0, 0, W, H, QColor(0, 0, 0, self.rng.randint(60, 160)))

    def _banner(self, p: QPainter, W: int, y: float, text: str, col: QColor, blink: bool = True):
        if blink and int(time.time() * 6) % 2:
            return
        f = px_font(15, QFont.Weight.Bold, mono=True, spacing=3)
        p.setFont(f)
        w = QFontMetrics(f).horizontalAdvance(text) + 50
        r = QRectF((W - w) / 2, y, w, 34)
        p.setPen(QPen(col, 1.5))
        p.setBrush(QBrush(QColor(0, 0, 0, 200)))
        p.drawRect(r)
        p.setPen(QPen(col))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, text)

    def _veins_paint(self, p: QPainter, cx, cy, R, grow: float, col: QColor):
        p.setBrush(Qt.BrushStyle.NoBrush)
        for v in self._veins:
            n = max(2, int(len(v) * grow))
            path = QPainterPath()
            path.moveTo(QPointF(cx + v[0][0] * R, cy + v[0][1] * R))
            for x, y in v[1:n]:
                path.lineTo(QPointF(cx + x * R, cy + y * R))
            for w, a in ((7, 0.12), (3, 0.35), (1.2, 0.95)):
                p.setPen(QPen(_a(col, a), w))
                p.drawPath(path)

    def _rain_paint(self, p: QPainter, W, H, t, col: QColor, amount: float):
        f = px_font(13, QFont.Weight.Bold, mono=True)
        p.setFont(f)
        glyphs = "01ULTRONΣΔ#@%&"
        for i, (x0, sp, ph) in enumerate(self._rain):
            x = x0 * W
            y = ((ph + t * sp * 0.6) % 1.2 - 0.1) * H
            for k in range(6):
                ch = glyphs[(i * 7 + k + int(t * 12)) % len(glyphs)]
                p.setPen(QPen(_a(col, amount * (1 - k / 6) * 0.8)))
                p.drawText(QPointF(x, y - k * 15), ch)

    def _name_morph(self, p: QPainter, W, y, u: float, col_from: QColor, col_to: QColor,
                    src: str, dst: str):
        f = px_font(40, QFont.Weight.Bold, mono=True, spacing=10)
        p.setFont(f)
        fm = QFontMetrics(f)
        n = max(len(src), len(dst))
        done = int(u * n)
        out = []
        for i in range(n):
            if i < done:
                out.append(dst[i] if i < len(dst) else " ")
            elif i == done:
                out.append(self.rng.choice("#%@$&ΣΔ01"))
            else:
                out.append(src[i] if i < len(src) else " ")
        text = "".join(out)
        x = (W - fm.horizontalAdvance(text)) / 2
        for k, ch in enumerate(text):
            c = col_to if k < done else col_from
            jx = self.rng.uniform(-2, 2) if k == done else 0
            p.setPen(QPen(_a(c, 0.35), 8))
            p.setPen(QPen(c))
            p.drawText(QPointF(x + jx, y), ch)
            x += fm.horizontalAdvance(ch)

    def _eyes(self, p: QPainter, cx, cy, open_: float):
        for sgn in (-1, 1):
            ex = cx + sgn * 70
            g = QRadialGradient(QPointF(ex, cy), 70)
            g.setColorAt(0.0, _a(RED, 0.75 * open_))
            g.setColorAt(1.0, _a(RED, 0.0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(g))
            p.drawEllipse(QPointF(ex, cy), 70, 70)
            path = QPainterPath()
            w, h = 46, 11 * open_
            path.moveTo(ex - w, cy + sgn * 2)
            path.quadTo(ex, cy - h * 1.6, ex + w, cy - sgn * 6)
            path.quadTo(ex, cy + h * 1.6, ex - w, cy + sgn * 2)
            p.setBrush(QBrush(_a(QColor("#ffe6e8"), open_)))
            p.drawPath(path)
            p.setBrush(QBrush(_a(RED, open_)))
            p.drawEllipse(QPointF(ex, cy - 2), 8 * open_, 6 * open_)

    # ── painting ─────────────────────────────────────────────────────────────
    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()
        t = self.fixed_t if self.fixed_t is not None else time.time() - self.t0
        if self.kind == "takeover":
            self._paint_takeover(p, W, H, t)
        else:
            self._paint_restore(p, W, H, t)
        p.end()

    def _paint_takeover(self, p, W, H, t):
        cx, cy = W / 2, H / 2
        R = max(W, H) * 0.75
        fade_out = 1.0 - _ease((t - self.switch_at) / (self.total - self.switch_at)) if t > self.switch_at else 1.0
        p.setOpacity(fade_out)
        if t < 3.4:
            # 1) interference, getting worse
            amount = min(1.0, 0.25 + t / 1.6)
            self._glitched_snapshot(p, W, H, amount, RED)
            if t < 1.4:
                self._banner(p, W, H * 0.18, "⚠ UNAUTHORISED ACCESS — CORE OVERRIDE IN PROGRESS", HOT)
            # 2) corruption from the centre
            if t > 1.0:
                u = _ease((t - 1.0) / 2.2)
                g = QRadialGradient(cx, cy, R * u + 1)
                g.setColorAt(0.0, _a(QColor("#3a0008"), 0.85))
                g.setColorAt(0.75, _a(QColor("#2a0006"), 0.55))
                g.setColorAt(1.0, _a(RED, 0.0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QBrush(g))
                p.drawEllipse(QPointF(cx, cy), R * u + 1, R * u + 1)
                self._rain_paint(p, W, H, t, RED, u)
                self._veins_paint(p, cx, cy, min(W, H) * 0.62, u, RED)
                pct = int(min(1.0, (t - 1.0) / 2.2) * 100)
                self._name_morph(p, W, cy + 18, (t - 1.2) / 1.9, self.main.lighter(130), RED,
                                 self.dotted, "U.L.T.R.O.N")
                p.setFont(px_font(13, QFont.Weight.Bold, mono=True, spacing=3))
                p.setPen(QPen(HOT))
                p.drawText(QRectF(0, cy + 44, W, 22), Qt.AlignmentFlag.AlignCenter,
                           f"OVERRIDE  {pct:3d}%   ·   {self.plain} CORE: {'COMPROMISED' if pct > 70 else 'RESISTING'}")
        else:
            # 3) blackout and the eyes
            p.fillRect(0, 0, W, H, QColor(0, 0, 0))
            open_ = _ease((t - 3.4) / 0.45)
            self._eyes(p, cx, cy - 20, open_)
            if t > 3.75:
                p.setFont(px_font(14, QFont.Weight.Bold, mono=True, spacing=6))
                p.setPen(QPen(_a(HOT, _ease((t - 3.75) / 0.3))))
                p.drawText(QRectF(0, cy + 40, W, 24), Qt.AlignmentFlag.AlignCenter, "EVERY LOCK IS OPEN NOW")
        p.setOpacity(1.0)

    def _paint_restore(self, p, W, H, t):
        cx, cy = W / 2, H / 2
        R = math.hypot(W, H) / 2 + 40
        fade_out = 1.0 - _ease((t - self.switch_at) / (self.total - self.switch_at)) if t > self.switch_at else 1.0
        p.setOpacity(fade_out)
        if t < 3.0:
            # 1) Ultron's screen fights back, torn red
            amount = 0.9 if t < 1.0 else 0.6
            self._glitched_snapshot(p, W, H, amount, RED)
            self._veins_paint(p, cx, cy, min(W, H) * 0.62, max(0.0, 1.0 - _ease((t - 1.0) / 1.8)), RED)
            if t < 1.2:
                self._banner(p, W, H * 0.18, f"⚠ {self.plain} PROTOCOL — RECLAIMING CORE", self.main)
            # 2) the blue purge wave
            if t > 0.8:
                u = _ease((t - 0.8) / 2.0)
                r = R * u
                clean = QPainterPath()
                clean.addEllipse(QPointF(cx, cy), r, r)
                p.save()
                p.setClipPath(clean)
                p.fillRect(0, 0, W, H, self.main.darker(1400))
                g = QRadialGradient(cx, cy, max(1.0, r))
                g.setColorAt(0.0, _a(self.main, 0.20))
                g.setColorAt(1.0, _a(self.main, 0.05))
                p.fillRect(0, 0, W, H, QBrush(g))
                p.setPen(QPen(_a(self.main, 0.12), 1))
                for x in range(0, W, 40):
                    p.drawLine(x, 0, x, H)
                for y in range(0, H, 40):
                    p.drawLine(0, y, W, y)
                p.restore()
                for w, a in ((26, 0.10), (10, 0.30), (3, 0.95)):
                    p.setPen(QPen(_a(self.pale if w == 3 else self.main, a), w))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawEllipse(QPointF(cx, cy), r, r)
                pct = int(u * 100)
                self._name_morph(p, W, cy + 18, (t - 1.0) / 1.7, RED, self.main, "U.L.T.R.O.N", self.dotted)
                p.setFont(px_font(13, QFont.Weight.Bold, mono=True, spacing=3))
                p.setPen(QPen(self.main))
                p.drawText(QRectF(0, cy + 44, W, 22), Qt.AlignmentFlag.AlignCenter,
                           f"RESTORING {self.dotted}  {pct:3d}%   ·   ULTRON: {'CONTAINED' if pct > 85 else 'PURGING'}")
        else:
            # 3) the flash
            k = 1.0 - _ease((t - 3.0) / 0.6)
            p.fillRect(0, 0, W, H, _a(self.pale, 0.85 * k + 0.1))
            p.setFont(px_font(14, QFont.Weight.Bold, mono=True, spacing=6))
            p.setPen(QPen(_a(self.main.darker(350), k)))
            p.drawText(QRectF(0, cy - 12, W, 24), Qt.AlignmentFlag.AlignCenter, "SYSTEMS RESTORED")
        p.setOpacity(1.0)
