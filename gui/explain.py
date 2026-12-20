"""gui/explain.py — Floating cards that explain something while JARVIS talks.

WHAT THIS IS
    Ask "explain black holes" and, besides the spoken answer, small HUD cards
    appear at the edge of the screen: a caption bubble with the one-line
    version, a timeline when the subject is a sequence, a photo, and a slowly
    turning wireframe sketch of the shape of the thing. They stay until the
    user closes them (the X on each card, or CLOSE ALL) or the next
    explanation replaces them.

THREADING
    Everything here is a widget, so it is created and touched ONLY on the Qt
    main thread. Nothing outside gui/ imports this file. Other threads reach
    it through `JarvisUI.show_explanation()`, which emits a signal that
    `MainWindow._show_explain` receives on the Qt thread — see AGENTS.md.

THE SPEC (what `show()` takes — a plain dict, every key optional)
    title          str    shown as the caption bubble's heading
    caption        str    the one-or-two-sentence explanation
    timeline       list   [{"label": "Star", "note": "burns fuel"}, ...]
    photo_path     str    a local image file
    photo_caption  str
    shape          str    sphere | torus | cube | pyramid | helix | disk
    shape_label    str
"""
from __future__ import annotations

import math
import os

from PyQt6.QtCore import (
    QPointF, QPropertyAnimation, QRectF, Qt, QTimer, pyqtSignal,
)
from PyQt6.QtGui import (
    QColor, QFontMetrics, QPainter, QPainterPath, QPen, QPixmap,
)
from PyQt6.QtWidgets import QApplication, QWidget

from gui.style import px_font
from gui.theme import C

_FLAGS = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
          | Qt.WindowType.WindowStaysOnTopHint)

SHAPES = ("sphere", "torus", "cube", "pyramid", "helix", "disk")


def _col(hex_: str, alpha: int = 255) -> QColor:
    c = QColor(hex_)
    c.setAlpha(max(0, min(255, int(alpha))))
    return c


# ─────────────────────────────────────────────────────────────────────────────
#  A card: frameless, always on top, never steals focus
# ─────────────────────────────────────────────────────────────────────────────
class _Card(QWidget):
    closed = pyqtSignal(object)

    TITLE_H = 24

    def __init__(self, title: str, w: int, h: int):
        super().__init__(None, _FLAGS)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        # A card appearing must not take the keyboard from whatever the user is
        # typing into — this is an overlay, not a dialog.
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.resize(w, h)
        self._title = (title or "").upper()[:28]
        self._drag_from = None
        self._fade = None

    # -- geometry -----------------------------------------------------------
    def body_rect(self) -> QRectF:
        return QRectF(12, self.TITLE_H + 6, self.width() - 24,
                      self.height() - self.TITLE_H - 18)

    def _close_rect(self) -> QRectF:
        return QRectF(self.width() - 26, 4, 18, 16)

    # -- show / hide --------------------------------------------------------
    def appear(self) -> None:
        self.setWindowOpacity(0.0)
        self.show()
        self._fade = QPropertyAnimation(self, b"windowOpacity", self)
        self._fade.setDuration(260)
        self._fade.setStartValue(0.0)
        self._fade.setEndValue(1.0)
        self._fade.start()

    def dismiss(self) -> None:
        self.closed.emit(self)
        self.close()
        self.deleteLater()

    # -- painting -----------------------------------------------------------
    def paint_body(self, p: QPainter, r: QRectF) -> None:      # override
        pass

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        w, h = self.width(), self.height()
        box = QRectF(1, 1, w - 2, h - 2)

        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_col(C.PANEL, 232))
        p.drawRoundedRect(box, 6, 6)
        p.setBrush(_col(C.PRI_GHO, 150))
        p.drawRoundedRect(QRectF(1, 1, w - 2, self.TITLE_H), 6, 6)

        p.setPen(QPen(_col(C.PRI_DIM, 200), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(box, 6, 6)

        # Corner brackets, the HUD's own mark.
        p.setPen(QPen(_col(C.PRI, 230), 1.6))
        L = 10
        for x, y, dx, dy in ((2, 2, 1, 1), (w - 2, 2, -1, 1),
                             (2, h - 2, 1, -1), (w - 2, h - 2, -1, -1)):
            p.drawLine(QPointF(x, y), QPointF(x + dx * L, y))
            p.drawLine(QPointF(x, y), QPointF(x, y + dy * L))

        p.setFont(px_font(11, mono=True, spacing=1.4))
        p.setPen(_col(C.TEXT, 235))
        p.drawText(QRectF(12, 3, w - 44, self.TITLE_H - 4),
                   Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   self._title)

        cr = self._close_rect()
        p.setPen(QPen(_col(C.TEXT_MED, 220), 1.4))
        cx, cy = cr.center().x(), cr.center().y()
        p.drawLine(QPointF(cx - 4, cy - 4), QPointF(cx + 4, cy + 4))
        p.drawLine(QPointF(cx - 4, cy + 4), QPointF(cx + 4, cy - 4))

        self.paint_body(p, self.body_rect())
        p.end()

    # -- mouse: close button and dragging by the title bar ------------------
    def mousePressEvent(self, ev) -> None:
        pos = ev.position()
        if ev.button() == Qt.MouseButton.LeftButton:
            if self._close_rect().adjusted(-4, -4, 4, 4).contains(pos):
                self.dismiss()
                return
            if pos.y() <= self.TITLE_H:
                self._drag_from = (ev.globalPosition().toPoint()
                                   - self.frameGeometry().topLeft())

    def mouseMoveEvent(self, ev) -> None:
        if self._drag_from is not None:
            self.move(ev.globalPosition().toPoint() - self._drag_from)

    def mouseReleaseEvent(self, _ev) -> None:
        self._drag_from = None


# ─────────────────────────────────────────────────────────────────────────────
#  Timeline
# ─────────────────────────────────────────────────────────────────────────────
class _TimelineCard(_Card):
    def __init__(self, items: list[dict]):
        super().__init__("timeline", 380, 168)
        self._items = items[:6]
        self._t = 0.0
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._tick)
        self._tmr.start(16)

    def _tick(self) -> None:
        self._t = min(1.0, self._t + 0.014)
        if self._t >= 1.0:
            self._tmr.stop()
        self.update()

    def paint_body(self, p: QPainter, r: QRectF) -> None:
        n = len(self._items)
        if not n:
            return
        pad = 56.0
        y = r.center().y()
        x0, x1 = r.left() + pad, r.right() - pad
        step = (x1 - x0) / (n - 1) if n > 1 else 0.0
        xs = [x0 + i * step for i in range(n)] if n > 1 else [r.center().x()]

        p.setPen(QPen(_col(C.BORDER_B, 255), 2))
        p.drawLine(QPointF(x0 - 14, y), QPointF(x1 + 14, y))
        reach = (x0 - 14) + self._t * ((x1 + 14) - (x0 - 14))
        p.setPen(QPen(_col(C.PRI, 255), 2))
        p.drawLine(QPointF(x0 - 14, y), QPointF(reach, y))

        lab_font = px_font(12, mono=True)
        note_font = px_font(10, mono=False)
        slot = max(70.0, step * 1.9) if n > 1 else 200.0
        for i, (it, x) in enumerate(zip(self._items, xs)):
            if x > reach + 1:
                continue
            p.setPen(QPen(_col(C.PRI, 255), 1.6))
            p.setBrush(_col(C.PANEL, 255))
            p.drawEllipse(QPointF(x, y), 5.5, 5.5)
            p.setBrush(_col(C.PRI, 255))
            p.drawEllipse(QPointF(x, y), 2.4, 2.4)

            above = (i % 2 == 0)
            label = str(it.get("label", ""))[:18]
            note = str(it.get("note", ""))[:34]
            box_h = 34.0
            top = y - 12 - box_h if above else y + 12
            rect = QRectF(x - slot / 2, top, slot, box_h)
            p.setFont(lab_font)
            fm = QFontMetrics(lab_font)
            nm = QFontMetrics(note_font)
            lab = fm.elidedText(label, Qt.TextElideMode.ElideRight, int(slot))
            nte = nm.elidedText(note, Qt.TextElideMode.ElideRight, int(slot))
            # Label nearest the dot, note beyond it.
            lh, nh = fm.height(), nm.height()
            if above:
                p.setPen(_col(C.WHITE, 255))
                p.drawText(QRectF(rect.left(), rect.bottom() - lh, slot, lh),
                           Qt.AlignmentFlag.AlignHCenter, lab)
                p.setFont(note_font)
                p.setPen(_col(C.TEXT_MED, 235))
                p.drawText(QRectF(rect.left(), rect.bottom() - lh - nh, slot, nh),
                           Qt.AlignmentFlag.AlignHCenter, nte)
            else:
                p.setPen(_col(C.WHITE, 255))
                p.drawText(QRectF(rect.left(), rect.top(), slot, lh),
                           Qt.AlignmentFlag.AlignHCenter, lab)
                p.setFont(note_font)
                p.setPen(_col(C.TEXT_MED, 235))
                p.drawText(QRectF(rect.left(), rect.top() + lh, slot, nh),
                           Qt.AlignmentFlag.AlignHCenter, nte)


# ─────────────────────────────────────────────────────────────────────────────
#  Photo
# ─────────────────────────────────────────────────────────────────────────────
class _PhotoCard(_Card):
    def __init__(self, pix: QPixmap, caption: str):
        super().__init__("photo", 260, 232)
        self._pix = pix
        self._caption = (caption or "")[:80]

    def paint_body(self, p: QPainter, r: QRectF) -> None:
        cap_h = 22.0
        img = QRectF(r.left(), r.top(), r.width(), r.height() - cap_h)
        p.setPen(QPen(_col(C.BORDER_B, 255), 1))
        p.setBrush(_col(C.BG, 255))
        p.drawRect(img)
        if not self._pix.isNull():
            scaled = self._pix.scaled(
                int(img.width()) - 2, int(img.height()) - 2,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            p.drawPixmap(
                int(img.center().x() - scaled.width() / 2),
                int(img.center().y() - scaled.height() / 2), scaled)
        p.setFont(px_font(11, mono=True))
        p.setPen(_col(C.TEXT_MED, 240))
        fm = QFontMetrics(p.font())
        p.drawText(QRectF(r.left(), r.bottom() - cap_h + 4, r.width(), cap_h),
                   Qt.AlignmentFlag.AlignCenter,
                   fm.elidedText(self._caption, Qt.TextElideMode.ElideRight,
                                 int(r.width())))


# ─────────────────────────────────────────────────────────────────────────────
#  Turning wireframe sketch
# ─────────────────────────────────────────────────────────────────────────────
def _circle(radius: float, y: float, n: int = 40) -> list[tuple]:
    return [(radius * math.cos(2 * math.pi * k / n), y,
             radius * math.sin(2 * math.pi * k / n)) for k in range(n + 1)]


def _polylines(shape: str) -> list[list[tuple]]:
    """A shape as a list of 3-D polylines, each point (x, y, z) in about -1..1."""
    out: list[list[tuple]] = []
    if shape == "cube":
        v = [(x, y, z) for x in (-.7, .7) for y in (-.7, .7) for z in (-.7, .7)]
        for i, a in enumerate(v):
            for j, b in enumerate(v):
                if i < j and sum(abs(a[k] - b[k]) > 1 for k in range(3)) == 1:
                    out.append([a, b])
    elif shape == "pyramid":
        top = (0.0, -.85, 0.0)
        base = [(-.7, .6, -.7), (.7, .6, -.7), (.7, .6, .7), (-.7, .6, .7)]
        for i, b in enumerate(base):
            out.append([top, b])
            out.append([b, base[(i + 1) % 4]])
    elif shape == "torus":
        R, r = .62, .27
        for a in range(0, 24):
            th = 2 * math.pi * a / 24
            out.append([((R + r * math.cos(ph)) * math.cos(th),
                         r * math.sin(ph),
                         (R + r * math.cos(ph)) * math.sin(th))
                        for ph in [2 * math.pi * k / 20 for k in range(21)]])
        for b in range(0, 12):
            ph = 2 * math.pi * b / 12
            out.append([((R + r * math.cos(ph)) * math.cos(th),
                         r * math.sin(ph),
                         (R + r * math.cos(ph)) * math.sin(th))
                        for th in [2 * math.pi * k / 40 for k in range(41)]])
    elif shape == "helix":
        for off in (0.0, math.pi):
            out.append([(.45 * math.cos(t + off), -.9 + 1.8 * t / (4 * math.pi),
                         .45 * math.sin(t + off))
                        for t in [4 * math.pi * k / 80 for k in range(81)]])
        for k in range(0, 81, 6):
            t = 4 * math.pi * k / 80
            out.append([(.45 * math.cos(t), -.9 + 1.8 * t / (4 * math.pi),
                         .45 * math.sin(t)),
                        (.45 * math.cos(t + math.pi),
                         -.9 + 1.8 * t / (4 * math.pi),
                         .45 * math.sin(t + math.pi))])
    elif shape == "disk":
        # A small sphere inside flat rings — a planet, a galaxy, an accretion disk.
        for rr in (.26, .5, .66, .82, .96):
            out.append(_circle(rr, 0.0, 56))
        for lat in (-.12, 0.0, .12):
            out.append(_circle(.16 * math.sqrt(max(0.0, 1 - (lat / .16) ** 2))
                               if abs(lat) < .16 else 0.0, lat, 24))
    else:   # sphere
        for lat in range(-60, 61, 30):
            y = math.sin(math.radians(lat))
            out.append(_circle(math.cos(math.radians(lat)) * .85, y * .85, 40))
        for lon in range(0, 180, 30):
            a = math.radians(lon)
            out.append([(.85 * math.cos(t) * math.cos(a), .85 * math.sin(t),
                         .85 * math.cos(t) * math.sin(a))
                        for t in [2 * math.pi * k / 40 for k in range(41)]])
    return out


class _SketchCard(_Card):
    def __init__(self, shape: str, label: str):
        super().__init__("sketch", 260, 232)
        self._lines = _polylines(shape if shape in SHAPES else "sphere")
        self._label = (label or "")[:28]
        self._yaw = 0.6
        self._pitch = 0.45
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._tick)
        self._tmr.start(33)

    def _tick(self) -> None:
        self._yaw += 0.022
        self.update()

    def _project(self, pt, cx: float, cy: float, scale: float):
        x, y, z = pt
        cyw, syw = math.cos(self._yaw), math.sin(self._yaw)
        x, z = x * cyw + z * syw, -x * syw + z * cyw
        cp, sp = math.cos(self._pitch), math.sin(self._pitch)
        y, z = y * cp - z * sp, y * sp + z * cp
        k = 1.0 / (1.0 - z * 0.28)
        return QPointF(cx + x * scale * k, cy + y * scale * k), z

    def paint_body(self, p: QPainter, r: QRectF) -> None:
        cap_h = 22.0
        area = QRectF(r.left(), r.top(), r.width(), r.height() - cap_h)
        cx, cy = area.center().x(), area.center().y()
        scale = min(area.width(), area.height()) * 0.46
        for line in self._lines:
            prev = None
            for pt in line:
                cur, z = self._project(pt, cx, cy, scale)
                if prev is not None:
                    depth = (z + 1.0) / 2.0
                    p.setPen(QPen(_col(C.PRI, 70 + 185 * max(0.0, min(1.0, depth))),
                                  1.2))
                    p.drawLine(prev, cur)
                prev = cur
        p.setFont(px_font(11, mono=True))
        p.setPen(_col(C.TEXT_MED, 240))
        p.drawText(QRectF(r.left(), r.bottom() - cap_h + 4, r.width(), cap_h),
                   Qt.AlignmentFlag.AlignCenter, self._label)


# ─────────────────────────────────────────────────────────────────────────────
#  Caption bubble — types itself out, then goes away on its own
# ─────────────────────────────────────────────────────────────────────────────
class _CaptionCard(_Card):
    def __init__(self, title: str, text: str, width: int):
        super().__init__(title or "explanation", width, 100)
        self._text = (text or "")[:400]
        self._shown = 0
        self._font = px_font(14)
        # Height from the real text, so a long caption is not clipped.
        fm = QFontMetrics(self._font)
        inner = width - 24
        rect = fm.boundingRect(0, 0, inner, 2000,
                               int(Qt.TextFlag.TextWordWrap), self._text)
        self.resize(width, self.TITLE_H + 6 + rect.height() + 22)
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._tick)
        self._tmr.start(22)
        self._life = QTimer(self)
        self._life.setSingleShot(True)
        self._life.timeout.connect(self.dismiss)
        self._life.start(int(12000 + len(self._text) * 45))

    def _tick(self) -> None:
        self._shown = min(len(self._text), self._shown + 1)
        if self._shown >= len(self._text):
            self._tmr.stop()
        self.update()

    def paint_body(self, p: QPainter, r: QRectF) -> None:
        p.setFont(self._font)
        p.setPen(_col(C.WHITE, 255))
        p.drawText(r, int(Qt.TextFlag.TextWordWrap), self._text[:self._shown])


# ─────────────────────────────────────────────────────────────────────────────
#  The board — owns the cards, places them, clears them
# ─────────────────────────────────────────────────────────────────────────────
class ExplainBoard:
    def __init__(self, window):
        self._win = window
        self._cards: list[_Card] = []
        self._clear_btn: _ClearPill | None = None

    # -- public -------------------------------------------------------------
    def show(self, spec: dict) -> None:
        spec = spec or {}
        self.close_all()
        scr = self._screen_rect()

        side: list[_Card] = []
        tl = [i for i in (spec.get("timeline") or []) if isinstance(i, dict)]
        if len(tl) >= 2:
            side.append(_TimelineCard(tl))
        path = str(spec.get("photo_path") or "")
        if path and os.path.isfile(path):
            pix = QPixmap(path)
            if not pix.isNull():
                side.append(_PhotoCard(pix, str(spec.get("photo_caption") or "")))
        if str(spec.get("shape") or "").lower() in SHAPES:
            side.append(_SketchCard(str(spec["shape"]).lower(),
                                    str(spec.get("shape_label") or "")))

        # Stack down the right-hand edge, top first.
        gap, margin = 12, 24
        y = scr.top() + 56
        for c in side:
            c.move(scr.right() - c.width() - margin, y)
            y += c.height() + gap
        self._track(side)

        caption = str(spec.get("caption") or "").strip()
        if caption:
            w = int(min(640, max(320, scr.width() - 120)))
            cap = _CaptionCard(str(spec.get("title") or ""), caption, w)
            cap.move(scr.left() + (scr.width() - w) // 2,
                     scr.bottom() - cap.height() - 36)
            self._track([cap])
            side.append(cap)

        for i, c in enumerate(side):
            QTimer.singleShot(140 * i, c.appear)

        if len(side) >= 2:
            self._clear_btn = _ClearPill(self.close_all)
            self._clear_btn.move(scr.right() - self._clear_btn.width() - margin,
                                 y)
            QTimer.singleShot(140 * len(side), self._clear_btn.appear)

    def close_all(self) -> None:
        for c in list(self._cards):
            try:
                c.dismiss()
            except Exception:
                pass
        self._cards.clear()
        if self._clear_btn is not None:
            try:
                self._clear_btn.close()
                self._clear_btn.deleteLater()
            except Exception:
                pass
            self._clear_btn = None

    # -- internals ----------------------------------------------------------
    def _track(self, cards: list[_Card]) -> None:
        for c in cards:
            self._cards.append(c)
            c.closed.connect(self._forget)

    def _forget(self, card) -> None:
        if card in self._cards:
            self._cards.remove(card)
        if len(self._cards) < 2 and self._clear_btn is not None:
            self._clear_btn.close()
            self._clear_btn.deleteLater()
            self._clear_btn = None

    def _screen_rect(self):
        try:
            scr = self._win.screen() or QApplication.primaryScreen()
        except Exception:
            scr = QApplication.primaryScreen()
        g = scr.availableGeometry()
        return g


class _ClearPill(_Card):
    def __init__(self, on_click):
        super().__init__("", 120, 30)
        self._on_click = on_click

    def paint_body(self, p: QPainter, r: QRectF) -> None:
        pass

    def paintEvent(self, _ev) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        box = QRectF(1, 1, self.width() - 2, self.height() - 2)
        path = QPainterPath()
        path.addRoundedRect(box, 14, 14)
        p.fillPath(path, _col(C.PANEL, 235))
        p.setPen(QPen(_col(C.PRI_DIM, 230), 1))
        p.drawPath(path)
        p.setFont(px_font(11, mono=True, spacing=1.2))
        p.setPen(_col(C.TEXT, 240))
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, "CLOSE ALL")
        p.end()

    def mousePressEvent(self, ev) -> None:
        if ev.button() == Qt.MouseButton.LeftButton:
            self._on_click()
