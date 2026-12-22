"""Live notes drawn straight onto the screen: a see-through layer that never takes clicks, and a small bar."""
from __future__ import annotations

import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QCursor, QFont, QFontMetrics, QGuiApplication, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QHBoxLayout, QPushButton, QWidget

from gui.notes_panel import BOX_H, BOX_W, TONES, layout

DRAW = 0.45                                     # seconds to draw one new box
_FLAGS = (Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
          | Qt.WindowType.WindowDoesNotAcceptFocus)


def sketch(box: QRectF, seed: int) -> QPainterPath:
    """A rounded box as if drawn by hand: the sides bow a little."""
    w = lambda i: ((seed * 31 + i * 17) % 7 - 3) * 0.9
    l, t, r, b, c = box.left(), box.top(), box.right(), box.bottom(), 12
    path = QPainterPath(QPointF(l + c, t))
    path.quadTo(QPointF((l + r) / 2, t + w(1)), QPointF(r - c, t))
    path.quadTo(QPointF(r, t), QPointF(r, t + c))
    path.quadTo(QPointF(r + w(2), (t + b) / 2), QPointF(r, b - c))
    path.quadTo(QPointF(r, b), QPointF(r - c, b))
    path.quadTo(QPointF((l + r) / 2, b + w(3)), QPointF(l + c, b))
    path.quadTo(QPointF(l, b), QPointF(l, b - c))
    path.quadTo(QPointF(l + w(4), (t + b) / 2), QPointF(l, t + c))
    path.quadTo(QPointF(l, t), QPointF(l + c, t))
    return path


def part(path: QPainterPath, share: float) -> QPainterPath:
    """The first `share` of a line, for drawing it stroke by stroke."""
    if share >= 1:
        return path
    out = QPainterPath(path.pointAtPercent(0))
    for i in range(1, int(40 * share) + 1):
        out.lineTo(path.pointAtPercent(i / 40))
    return out


class Ink(QWidget):
    """The drawing itself."""

    def __init__(self):
        super().__init__(None, _FLAGS | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.map: dict = {}
        self.spots: dict = {}
        self.born: dict = {}
        self.caption, self.review = "", []
        self._tick = QTimer(self)
        self._tick.timeout.connect(self._frame)

    def show_map(self, data: dict) -> None:
        now, fresh = time.monotonic(), 0
        born = {}
        for n in data["nodes"]:
            key = n["text"]
            if key not in self.born:
                born[key] = now + fresh * 0.12      # one after another, like a pen
                fresh += 1
            else:
                born[key] = self.born[key]
        self.map, self.spots, self.born = data, layout(data["nodes"], data["kind"] == "flow"), born
        self._tick.start(30)
        self.update()

    def clear(self) -> None:
        self.map, self.spots, self.born, self.caption, self.review = {}, {}, {}, "", []
        self.update()

    def _frame(self) -> None:
        self.update()
        if not self.born or time.monotonic() - max(self.born.values()) > DRAW:
            self._tick.stop()

    def placing(self) -> tuple[float, float, float]:
        """(scale, x, y): the diagram sits on the right of the screen and always fits."""
        wide = max(x for x, _y, _t in self.spots.values()) + BOX_W + 20
        tall = max(y for _x, y, _t in self.spots.values()) + BOX_H + 20
        k = min(1.25, self.width() * 0.66 / wide, self.height() * 0.76 / tall)
        return k, self.width() - wide * k - 24, max(70.0, (self.height() - tall * k) / 2)

    def _label(self, p: QPainter, text: str, box: QRectF, color: str) -> None:
        p.setPen(QPen(QColor(color), 2))
        p.setBrush(QColor(10, 14, 26, 225))
        p.drawRoundedRect(box, 12, 12)
        p.setPen(QColor("#f4f7ff"))
        p.drawText(box.adjusted(12, 6, -12, -6),
                   int(Qt.AlignmentFlag.AlignVCenter) | int(Qt.TextFlag.TextWordWrap), text)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = QFont(p.font())
        font.setPixelSize(15)
        p.setFont(font)
        if self.caption:
            wide = min(self.width() * 0.6, QFontMetrics(font).horizontalAdvance(self.caption) + 40)
            self._label(p, self.caption, QRectF((self.width() - wide) / 2, 14, wide, 40), TONES[0])
        if self.review:
            text, wide = "\n\n".join(self.review), min(560, int(self.width() * 0.3))
            tall = QFontMetrics(font).boundingRect(0, 0, wide - 24, 4000,
                                                   int(Qt.TextFlag.TextWordWrap), text).height() + 24
            self._label(p, text, QRectF(24, max(70, self.height() - tall - 90), wide, tall), TONES[2])
        if not self.map:
            return
        k, ox, oy = self.placing()
        p.translate(ox, oy)
        p.scale(k, k)
        now = time.monotonic()
        nodes, flow = self.map["nodes"], self.map["kind"] == "flow"
        share = {n["id"]: max(0.0, min(1.0, (now - self.born[n["text"]]) / DRAW)) for n in nodes}
        links = ([(a["id"], b["id"]) for a, b in zip(nodes, nodes[1:])] if flow
                 else [(n["parent"], n["id"]) for n in nodes if n["parent"]])
        for start, end in links:
            x1, y1, _ = self.spots[start]
            x2, y2, tone = self.spots[end]
            a = QPointF(x1 + BOX_W / 2, y1 + BOX_H) if flow else QPointF(x1 + BOX_W, y1 + BOX_H / 2)
            b = QPointF(x2 + BOX_W / 2, y2) if flow else QPointF(x2, y2 + BOX_H / 2)
            path = QPainterPath(a)
            bend = QPointF(0, 16) if flow else QPointF(23, 0)
            path.cubicTo(a + bend, b - bend, b)
            p.setBrush(Qt.BrushStyle.NoBrush)
            for pen in (QPen(QColor(0, 0, 0, 170), 6), QPen(QColor(TONES[tone]), 3)):   # readable on anything
                p.setPen(pen)
                p.drawPath(part(path, share[end]))
        for i, n in enumerate(nodes):
            x, y, tone = self.spots[n["id"]]
            s = share[n["id"]]
            if s <= 0:
                continue
            path = sketch(QRectF(x, y, BOX_W, BOX_H), sum(map(ord, n["text"])))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(10, 14, 26, int(228 * s)))
            p.drawPath(path)
            pen = QPen(QColor(TONES[tone]), 3)
            if n.get("draft"):
                pen.setStyle(Qt.PenStyle.DashLine)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(part(path, s))
            ink = QColor("#f4f7ff")
            ink.setAlphaF(s)
            p.setPen(ink)
            font.setPixelSize(14)
            p.setFont(font)
            p.drawText(QRectF(x + 9, y + 3, BOX_W - 18, BOX_H - 6),
                       int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWordWrap), n["text"])


class Overlay:
    """The ink on the screen under the cursor, plus a little bar that can be clicked."""

    def __init__(self, buttons):
        self.ink = Ink()
        self.bar = QWidget(None, _FLAGS)
        self.bar.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.bar.setStyleSheet("QWidget{background:#0b101c;} QPushButton{background:#17213a;color:#e9eefb;"
                               "border:1px solid #2d3c60;border-radius:11px;padding:10px 16px;font-size:14px;}"
                               "QPushButton:hover{background:#263760;border-color:#8fe3ff;}")
        row = QHBoxLayout(self.bar)
        row.setContentsMargins(8, 8, 8, 8)
        row.setSpacing(6)
        for i, (text, slot, tip) in enumerate(buttons):
            b = QPushButton(text)
            b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            if i == 0:                               # the one most people want
                b.setStyleSheet("background:#8fe3ff;color:#07101c;font-weight:700;border:none;")
            b.clicked.connect(lambda _=False, s=slot: s())
            row.addWidget(b)

    def show(self) -> None:
        screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        area = screen.availableGeometry()
        self.ink.setGeometry(area)
        self.ink.show()
        self.bar.adjustSize()
        self.bar.move(area.left() + 24, area.bottom() - self.bar.height() - 24)
        self.bar.show()

    def hide(self) -> None:
        self.ink.hide()
        self.bar.hide()

    def visible(self) -> bool:
        return self.ink.isVisible()
