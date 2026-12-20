"""gui/annotate.py — drawing on top of the user's screen to explain it.

The Roamies idea, built in: the assistant circles the thing you asked about,
points an arrow at it and writes a short label beside it — in whatever app you
are in. Two widgets:

  AnnotationOverlay   a transparent, CLICK-THROUGH, always-on-top layer over one
                      monitor. It draws marks that animate in like a marker on
                      glass: glowing boxes, hand-drawn circles, curved arrows,
                      underlines, numbered labels with leader lines.
                      Walkthrough mode shows one step at a time with the rest of
                      the screen dimmed, and moves on when you click the
                      highlighted control (Windows), say "next", or press
                      Ctrl+Shift+→. Esc twice clears everything.

  RegionPicker        "Ask about an area": a veil over the screen; drag a box
                      round the confusing part (or just click for the whole
                      screen). Esc cancels.

Coordinates: marks arrive in the mouse coordinate space of core/screenview
(physical pixels on Windows, points on macOS, pixels on X11) together with the
monitor rectangle they belong to. This file maps them onto Qt's own
device-independent pixels by measuring the ratio, so they land on the right
control at 100 %, 150 % or Retina scaling alike.

Qt thread only. Plugins reach it through JarvisUI.show_annotations() etc.
"""
from __future__ import annotations

import math
import platform
import time

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import (QBrush, QColor, QCursor, QFont, QFontMetrics, QPainter,
                         QPainterPath, QPen, QPolygonF, QRegion)
from PyQt6.QtWidgets import QApplication, QWidget

from gui.style import px_font
from gui.theme import C, qcol

_OS = platform.system()
_FLAGS = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
          | Qt.WindowType.WindowStaysOnTopHint)
KINDS = ("box", "circle", "arrow", "underline", "spot")


def _a(c: QColor, alpha: float) -> QColor:
    c = QColor(c)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


def screen_for(mon: dict):
    """(QScreen, k) for a monitor rect in mouse coordinates; k = mouse units per
    Qt pixel. Matched by physical size first, then by position."""
    screens = QApplication.screens() or [QApplication.primaryScreen()]
    mw, mh = float(mon.get("width") or 0), float(mon.get("height") or 0)
    best, score = None, 1e18
    for s in screens:
        g = s.geometry()
        for k in (1.0, float(s.devicePixelRatio() or 1.0)):
            d = abs(g.width() * k - mw) + abs(g.height() * k - mh)
            d += 0.001 * (abs(g.x() * k - mon.get("left", 0)) + abs(g.y() * k - mon.get("top", 0)))
            if d < score:
                best, score = (s, k), d
    if best is None:
        s = QApplication.primaryScreen()
        return s, 1.0
    s, k = best
    if mw > 0 and s.geometry().width() > 0:
        k = mw / s.geometry().width()
    return s, k


# ─────────────────────────────────────────────────────────────────────────────
class AnnotationOverlay(QWidget):
    finished = pyqtSignal()
    stepped = pyqtSignal(int, int)          # current step (1-based), total

    def __init__(self):
        super().__init__(None, _FLAGS | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self._marks: list[dict] = []
        self._title = ""
        self._walk = False
        self._steps: list[int] = []
        self._cur = 0
        self._t0 = 0.0
        self._step_t0 = 0.0
        self._hold = 45.0
        self._mon = {}
        self._k = 1.0
        self._origin = QPointF(0, 0)
        self._esc_last = 0.0
        self._esc_was = False
        self._lb_was = False
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._tick)

    # ── public ───────────────────────────────────────────────────────────────
    def show_spec(self, spec: dict) -> None:
        mon = dict(spec.get("monitor") or {})
        scr, k = screen_for(mon) if mon else (QApplication.primaryScreen(), 1.0)
        g = scr.geometry()
        self._mon, self._k = mon, (k or 1.0)
        self._origin = QPointF(g.x(), g.y())
        self.setGeometry(g)
        self._title = str(spec.get("title") or "")[:90]
        self._walk = bool(spec.get("walkthrough"))
        self._hold = float(spec.get("hold") or (600 if self._walk else 45))
        self._marks = []
        for i, m in enumerate(spec.get("marks") or []):
            r = m.get("rect") or []
            if len(r) != 4:
                continue
            rect = self._to_qt(r)
            if rect.width() < 2 or rect.height() < 2:
                continue
            kind = str(m.get("kind") or "box").lower()
            self._marks.append({
                "rect": rect, "kind": kind if kind in KINDS else "box",
                "label": " ".join(str(m.get("label") or "").split())[:160],
                "step": int(m.get("step") or (i + 1)), "i": i,
            })
        self._steps = sorted({m["step"] for m in self._marks})
        self._cur = 0
        self._t0 = self._step_t0 = time.monotonic()
        if not self._marks and not self._title:
            self.clear()
            return
        self.show()
        self.raise_()
        self._tmr.start(16)
        self._emit_step()

    def step(self, delta: int) -> None:
        if not self._walk or not self._steps:
            return
        n = max(0, min(len(self._steps) - 1, self._cur + int(delta)))
        if n == self._cur and delta > 0 and self._cur == len(self._steps) - 1:
            self.clear()
            return
        self._cur = n
        self._step_t0 = time.monotonic()
        self._emit_step()
        self.update()

    def clear(self) -> None:
        self._tmr.stop()
        self._marks = []
        self.hide()
        self.finished.emit()

    def _emit_step(self):
        if self._walk and self._steps:
            self.stepped.emit(self._cur + 1, len(self._steps))

    # ── geometry ─────────────────────────────────────────────────────────────
    def _to_qt(self, r) -> QRectF:
        l, t, w, h = (float(v) for v in r)
        k = self._k or 1.0
        x = (l - self._mon.get("left", 0)) / k
        y = (t - self._mon.get("top", 0)) / k
        return QRectF(x, y, w / k, h / k)

    # ── per frame ────────────────────────────────────────────────────────────
    def _tick(self):
        now = time.monotonic()
        if now - self._t0 > self._hold:
            self.clear()
            return
        if _OS == "Windows":
            try:
                import ctypes
                ks = ctypes.windll.user32.GetAsyncKeyState
                esc = bool(ks(0x1B) & 0x8000)
                if esc and not self._esc_was:
                    if now - self._esc_last < 0.9:
                        self.clear()
                        return
                    self._esc_last = now
                self._esc_was = esc
                # walkthrough: a click on the highlighted control moves on
                lb = bool(ks(0x01) & 0x8000)
                if self._walk and lb and not self._lb_was and now - self._step_t0 > 0.5:
                    p = QCursor.pos() - self.geometry().topLeft()
                    for m in self._current():
                        if m["rect"].adjusted(-12, -12, 12, 12).contains(QPointF(p)):
                            QTimer.singleShot(450, lambda: self.step(+1))
                            break
                self._lb_was = lb
                ctrl = bool(ks(0x11) & 0x8000) and bool(ks(0x10) & 0x8000)
                right = bool(ks(0x27) & 0x8000)
                left = bool(ks(0x25) & 0x8000)
                if ctrl and (right or left) and now - self._step_t0 > 0.35:
                    self.step(+1 if right else -1)
            except Exception:
                pass
        self.update()

    def _current(self) -> list[dict]:
        if not self._walk or not self._steps:
            return self._marks
        s = self._steps[self._cur]
        return [m for m in self._marks if m["step"] == s]

    # ── painting ─────────────────────────────────────────────────────────────
    def paintEvent(self, _):
        p = QPainter(self)
        if not p.isActive():
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        now = time.monotonic()
        acc = qcol(C.PRI)
        W, H = self.width(), self.height()
        fade_out = min(1.0, max(0.0, (self._t0 + self._hold - now) / 0.6))

        cur = self._current()
        if self._walk and cur:
            # spotlight: dim everything except the current targets
            veil = QRegion(QRect(0, 0, W, H))
            for m in cur:
                veil = veil.subtracted(QRegion(m["rect"].adjusted(-14, -14, 14, 14).toRect(),
                                               QRegion.RegionType.Ellipse
                                               if m["kind"] == "circle" else QRegion.RegionType.Rectangle))
            p.save()
            p.setClipRegion(veil)
            age = min(1.0, (now - self._step_t0) / 0.35)
            p.fillRect(0, 0, W, H, _a(QColor("#000000"), 0.38 * age * fade_out))
            p.restore()
            # earlier steps: faint ticks
            done = set(self._steps[:self._cur])
            for m in self._marks:
                if m["step"] in done:
                    self._tick_mark(p, m["rect"], _a(acc, 0.55 * fade_out))

        start = self._step_t0 if self._walk else self._t0
        title_box = self._title_rect(cur) if self._title else None
        placed: list[QRectF] = [title_box] if title_box is not None else []
        for j, m in enumerate(cur):
            t = (now - start - j * 0.28) / 0.55
            if t <= 0:
                continue
            prog = min(1.0, t)
            prog = 1 - (1 - prog) ** 3                   # ease out
            pulse = 0.75 + 0.25 * math.sin((now - start) * 4.0 + j)
            col = _a(acc, fade_out)
            self._draw_mark(p, m, prog, pulse, col)
            if m["label"] and prog > 0.35:
                self._draw_label(p, m, min(1.0, (prog - 0.35) / 0.4) * fade_out, acc, placed)

        if title_box is not None:
            self._draw_title(p, acc, fade_out, title_box)
        p.end()

    def _glow(self, p: QPainter, path: QPainterPath, col: QColor, width: float = 3.0):
        p.setBrush(Qt.BrushStyle.NoBrush)
        for w, a in ((width * 5, 0.10), (width * 2.4, 0.25), (width, 1.0)):
            pen = QPen(_a(col, col.alphaF() * a), w)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawPath(path)

    @staticmethod
    def _partial(points: list[QPointF], prog: float) -> QPainterPath:
        path = QPainterPath()
        n = max(2, int(len(points) * prog))
        path.moveTo(points[0])
        for q in points[1:n]:
            path.lineTo(q)
        return path

    def _draw_mark(self, p, m, prog, pulse, col):
        r: QRectF = m["rect"]
        kind = m["kind"]
        if kind == "circle":
            cx, cy = r.center().x(), r.center().y()
            rx, ry = r.width() / 2 + 14, r.height() / 2 + 12
            seed = m["i"] * 1.7
            pts = []
            for i in range(97):                      # a hand-drawn loop, slightly overshooting
                a = -2.2 + i / 96 * (math.tau + 0.45)
                wob = 1 + 0.04 * math.sin(a * 3 + seed) + 0.02 * math.sin(a * 7 + seed)
                grow = 1 + 0.06 * (i / 96)
                pts.append(QPointF(cx + math.cos(a) * rx * wob * grow, cy + math.sin(a) * ry * wob))
            self._glow(p, self._partial(pts, prog), _a(col, col.alphaF() * pulse), 3.2)
        elif kind == "underline":
            y = r.bottom() + 6
            pts = [QPointF(r.left() + (r.width()) * i / 60,
                           y + 3 * math.sin(i / 60 * math.tau * 3)) for i in range(61)]
            self._glow(p, self._partial(pts, prog), col, 3.0)
        elif kind == "spot":
            g = r.adjusted(-10, -10, 10, 10)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QBrush(_a(col, 0.18 * prog * col.alphaF())))
            p.drawRoundedRect(g, 10, 10)
            path = QPainterPath()
            path.addRoundedRect(g, 10, 10)
            self._glow(p, path, _a(col, col.alphaF() * prog * pulse), 2.0)
        elif kind == "arrow":
            self._arrow(p, r, prog, col, m["i"])
        else:                                        # box, drawn round its perimeter
            g = r.adjusted(-6, -6, 6, 6)
            pts = []
            corners = [g.topLeft(), g.topRight(), g.bottomRight(), g.bottomLeft(), g.topLeft()]
            for a, b in zip(corners, corners[1:]):
                for i in range(24):
                    u = i / 24
                    pts.append(QPointF(a.x() + (b.x() - a.x()) * u, a.y() + (b.y() - a.y()) * u))
            pts.append(g.topLeft())
            self._glow(p, self._partial(pts, prog), _a(col, col.alphaF() * pulse), 2.6)
            # corner ticks for a HUD feel
            if prog > 0.9:
                p.setPen(QPen(_a(col, col.alphaF()), 3))
                L = 10
                for (x, y, sx, sy) in ((g.left(), g.top(), 1, 1), (g.right(), g.top(), -1, 1),
                                       (g.left(), g.bottom(), 1, -1), (g.right(), g.bottom(), -1, -1)):
                    p.drawLine(QPointF(x - 3 * sx, y), QPointF(x + L * sx, y))
                    p.drawLine(QPointF(x, y - 3 * sy), QPointF(x, y + L * sy))

    def _arrow(self, p, r: QRectF, prog, col, seed):
        W, H = self.width(), self.height()
        tip = QPointF(r.center().x(), r.center().y())
        # come in from the side with the most room, on a gentle curve
        dx = -1 if r.center().x() > W / 2 else 1
        dy = -1 if r.center().y() > H / 2 else 1
        tail = QPointF(tip.x() + dx * 150, tip.y() + dy * 110)
        edge = QPointF(tip.x() + dx * (r.width() / 2 + 6), tip.y() + dy * (r.height() / 2 + 6))
        ctrl = QPointF((tail.x() + edge.x()) / 2 + dy * 40, (tail.y() + edge.y()) / 2 - dx * 30)
        pts = []
        for i in range(41):
            u = i / 40
            x = (1 - u) ** 2 * tail.x() + 2 * (1 - u) * u * ctrl.x() + u * u * edge.x()
            y = (1 - u) ** 2 * tail.y() + 2 * (1 - u) * u * ctrl.y() + u * u * edge.y()
            pts.append(QPointF(x, y))
        self._glow(p, self._partial(pts, prog), col, 3.2)
        if prog > 0.95:
            a, b = pts[-3], pts[-1]
            ang = math.atan2(b.y() - a.y(), b.x() - a.x())
            head = QPainterPath()
            head.moveTo(QPointF(b.x() - 16 * math.cos(ang - 0.45), b.y() - 16 * math.sin(ang - 0.45)))
            head.lineTo(b)
            head.lineTo(QPointF(b.x() - 16 * math.cos(ang + 0.45), b.y() - 16 * math.sin(ang + 0.45)))
            self._glow(p, head, col, 3.2)

    def _tick_mark(self, p, r: QRectF, col):
        c = QPointF(r.right() + 4, r.top() - 4)
        path = QPainterPath()
        path.moveTo(c + QPointF(-7, 0))
        path.lineTo(c + QPointF(-2, 5))
        path.lineTo(c + QPointF(8, -6))
        self._glow(p, path, col, 2.2)

    def _draw_label(self, p, m, alpha, acc, placed: list):
        r: QRectF = m["rect"]
        W, H = self.width(), self.height()
        f = px_font(14, QFont.Weight.DemiBold)
        fm = QFontMetrics(f)
        text = m["label"]
        maxw = 300
        tr = fm.boundingRect(QRect(0, 0, maxw, 400), int(Qt.TextFlag.TextWordWrap), text)
        bw, bh = tr.width() + 46, tr.height() + 18
        cands = [QRectF(r.right() + 28, r.center().y() - bh / 2, bw, bh),
                 QRectF(r.left() - 28 - bw, r.center().y() - bh / 2, bw, bh),
                 QRectF(r.center().x() - bw / 2, r.bottom() + 24, bw, bh),
                 QRectF(r.center().x() - bw / 2, r.top() - 24 - bh, bw, bh)]
        box = None
        for c in cands:
            inside = c.left() >= 6 and c.top() >= 6 and c.right() <= W - 6 and c.bottom() <= H - 6
            if inside and not any(c.intersects(o) for o in placed):
                box = c
                break
        if box is None:
            box = cands[0]
            box.moveLeft(max(6, min(W - bw - 6, box.left())))
            box.moveTop(max(6, min(H - bh - 6, box.top())))
        placed.append(box)
        # leader line
        tgt = QPointF(min(max(box.center().x(), r.left()), r.right()),
                      min(max(box.center().y(), r.top()), r.bottom()))
        p.setPen(QPen(_a(acc, 0.8 * alpha), 1.4, Qt.PenStyle.DashLine))
        p.drawLine(box.center(), tgt)
        # card
        p.setPen(QPen(_a(acc, 0.95 * alpha), 1.4))
        p.setBrush(QBrush(_a(QColor("#05080c"), 0.90 * alpha)))
        p.drawRoundedRect(box, 9, 9)
        # step badge
        bc = QPointF(box.left() + 17, box.top() + 17)
        p.setBrush(QBrush(_a(acc, alpha)))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(bc, 10, 10)
        p.setFont(px_font(11, QFont.Weight.Bold))
        p.setPen(QPen(_a(QColor("#000000"), alpha)))
        p.drawText(QRectF(bc.x() - 10, bc.y() - 10, 20, 20), Qt.AlignmentFlag.AlignCenter, str(m["step"]))
        p.setFont(f)
        p.setPen(QPen(_a(QColor("#f4f8ff"), alpha)))
        p.drawText(QRectF(box.left() + 34, box.top() + 9, bw - 44, bh - 14),
                   int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignLeft), text)

    def _hint(self) -> str:
        hint = ("Click the highlighted spot · say “next” · Ctrl+Shift+→    Esc ×2 closes"
                if self._walk else "Esc ×2 closes")
        if self._walk and self._steps:
            hint = f"Step {self._cur + 1} of {len(self._steps)}  ·  " + hint
        return hint

    def _title_rect(self, cur) -> QRectF:
        """Top centre, unless that would cover something being explained."""
        W, H = self.width(), self.height()
        fm = QFontMetrics(px_font(15, QFont.Weight.Bold))
        fm2 = QFontMetrics(px_font(11))
        w = max(fm.horizontalAdvance(self._title), fm2.horizontalAdvance(self._hint())) + 48
        top = QRectF((W - w) / 2, 18, w, 54)
        grown = top.adjusted(-30, -18, 30, 40)
        if any(grown.intersects(m["rect"]) for m in cur):
            bottom = QRectF((W - w) / 2, H - 54 - 22, w, 54)
            if not any(bottom.adjusted(-30, -40, 30, 18).intersects(m["rect"]) for m in cur):
                return bottom
            return QRectF(W - w - 18, H - 54 - 22, w, 54)
        return top

    def _draw_title(self, p, acc, alpha, box: QRectF):
        f = px_font(15, QFont.Weight.Bold)
        hint = self._hint()
        p.setPen(QPen(_a(acc, 0.9 * alpha), 1.4))
        p.setBrush(QBrush(_a(QColor("#05080c"), 0.88 * alpha)))
        p.drawRoundedRect(box, 12, 12)
        p.setFont(f)
        p.setPen(QPen(_a(QColor("#ffffff"), alpha)))
        p.drawText(QRectF(box.left(), box.top() + 6, box.width(), 24), Qt.AlignmentFlag.AlignCenter, self._title)
        p.setFont(px_font(11))
        p.setPen(QPen(_a(acc, alpha)))
        p.drawText(QRectF(box.left(), box.top() + 30, box.width(), 18), Qt.AlignmentFlag.AlignCenter, hint)


# ─────────────────────────────────────────────────────────────────────────────
class RegionPicker(QWidget):
    """Drag a box round part of the screen. Emits (rect in mouse coords, monitor)."""
    picked = pyqtSignal(object, object)
    cancelled = pyqtSignal()

    def __init__(self):
        super().__init__(None, _FLAGS)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self._a = self._b = None
        self._mon = {}
        self._k = 1.0

    def start(self, mon: dict | None = None):
        if mon is None:
            scr = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
            mon = self._mon_of(scr)
        scr, k = screen_for(mon)
        self._mon, self._k = mon, k
        self.setGeometry(scr.geometry())
        self._a = self._b = None
        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()

    @staticmethod
    def _mon_of(scr) -> dict:
        try:
            from core import screenview
            mons = screenview.monitors()[1:]
            g = scr.geometry()
            k = float(scr.devicePixelRatio() or 1.0)
            for m in mons:
                for kk in (1.0, k):
                    if abs(m["width"] - g.width() * kk) < 4 and abs(m["height"] - g.height() * kk) < 4:
                        return m
            if mons:
                return mons[0]
        except Exception:
            pass
        g = scr.geometry()
        return {"left": g.x(), "top": g.y(), "width": g.width(), "height": g.height()}

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        acc = qcol(C.PRI)
        W, H = self.width(), self.height()
        sel = None
        if self._a is not None and self._b is not None:
            sel = QRectF(self._a, self._b).normalized()
        veil = QRegion(QRect(0, 0, W, H))
        if sel is not None:
            veil = veil.subtracted(QRegion(sel.toRect()))
        p.setClipRegion(veil)
        p.fillRect(0, 0, W, H, _a(QColor("#000000"), 0.42))
        p.setClipping(False)
        if sel is not None:
            p.setPen(QPen(acc, 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(sel, 6, 6)
        p.setFont(px_font(15, QFont.Weight.DemiBold))
        p.setPen(QPen(QColor("#ffffff")))
        p.drawText(QRectF(0, 24, W, 30), Qt.AlignmentFlag.AlignCenter,
                   "Drag round the part you want explained  ·  click for the whole screen  ·  Esc to cancel")
        p.end()

    def mousePressEvent(self, e):
        self._a = self._b = e.position()
        self.update()

    def mouseMoveEvent(self, e):
        if self._a is not None:
            self._b = e.position()
            self.update()

    def mouseReleaseEvent(self, e):
        if self._a is None:
            return
        sel = QRectF(self._a, e.position()).normalized()
        self.hide()
        k = self._k or 1.0
        if sel.width() < 12 or sel.height() < 12:
            rect = None                                  # a click: the whole screen
        else:
            rect = [int(self._mon.get("left", 0) + sel.left() * k),
                    int(self._mon.get("top", 0) + sel.top() * k),
                    int(sel.width() * k), int(sel.height() * k)]
        self.picked.emit(rect, dict(self._mon))

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.hide()
            self.cancelled.emit()
            return
        super().keyPressEvent(e)
