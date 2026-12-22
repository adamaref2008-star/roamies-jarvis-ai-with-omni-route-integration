"""The little window's own switching scenes: small, snappy and nothing like the big ones.

JARVIS flips over in tiles, Ultron glitches the box like bad tape, Friday clips on an ID badge,
EV drops out of a capsule machine, and Vision and Wanda open a love letter.
"""
from __future__ import annotations

import math
import random

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

from gui import cinema
from gui.cinema import _c, _clamp, _face, _glow, _heart, _out

NAMES = {k: v[0] for k, v in cinema.SHOWS.items()}


def _text(p, rect, words, size, colour, bold=True, spacing=0.0):
    font = QFont("Arial")
    font.setPixelSize(max(8, int(size)))
    font.setBold(bold)
    font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, spacing)
    p.setFont(font)
    p.setPen(colour)
    p.drawText(rect, int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWordWrap), words)


def _caption(p, k, w, h, k_in, line, ink="#ffffff", sub="#cfd6e6"):
    _, main, _, _, _ = cinema.SHOWS[k]
    y = h * 0.66 + (1 - _out(k_in)) * 30
    name = NAMES[k]
    size = min(w * 0.11, (w * 0.86) / (len(name) * 0.68))
    _text(p, QRectF(0, y, w, size * 1.6), name, size, _c(ink, k_in), spacing=2)
    _text(p, QRectF(w * 0.08, y + size * 1.7, w * 0.84, h * 0.12), line, w * 0.042, _c(sub, k_in), bold=False)


def _jarvis(p, t, w, h, cx, cy, face, line, main, second, switch_at):
    cols, rows = 5, 8
    tw, th = w / cols, h / rows
    for row in range(rows):
        for col in range(cols):
            turn = _clamp((t - (row + col) * 0.07) / 0.45)        # a wave of flipping tiles
            if turn <= 0:
                continue
            wide = abs(math.cos(turn * math.pi))
            box = QRectF(col * tw + tw * (1 - wide) / 2, row * th, tw * wide, th)
            p.setBrush(_c("#06162c" if turn > 0.5 else main))
            p.setPen(QPen(_c(main, 0.45), 1))
            p.drawRect(box)
    k = _clamp((t - switch_at) / 0.5)
    if k > 0:
        for i in range(3):
            rad = w * (0.2 + i * 0.055)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(_c(main if i != 1 else second, k * (0.9 - i * 0.2)), 3 - i * 0.7))
            p.drawArc(QRectF(cx - rad, cy - rad, rad * 2, rad * 2),
                      int((t * (70 + i * 40) * (-1) ** i) * 16), int(250 - i * 50) * 16)
        _face(p, face, cx, cy, w * 0.34 * (0.7 + 0.3 * _out(k)), k)
        _caption(p, "jarvis", w, h, k, line, sub="#9fdcff")


def _ultron(p, t, w, h, cx, cy, face, line, main, second, switch_at):
    rng = random.Random(int(t * 20))
    p.fillRect(QRectF(0, 0, w, h), _c("#0a0001", _out(t / 0.6)))
    for _ in range(int(22 * max(0.0, 1 - (t - switch_at) / 1.2))):    # tape tearing
        y, tall = rng.random() * h, 2 + rng.random() * 18
        p.fillRect(QRectF((rng.random() - 0.5) * w * 0.6, y, w, tall),
                   _c(rng.choice((main, "#ffffff", "#40050a")), rng.random() * 0.5))
    if t < switch_at:
        _text(p, QRectF((rng.random() - 0.5) * 8, cy - 20, w, 40), "SIGNAL LOST" if int(t * 9) % 2 else "S1GN4L L0$T",
              w * 0.08, _c(main), spacing=3)
    k = _clamp((t - switch_at) / 0.35)
    if k > 0:
        jitter = (rng.random() - 0.5) * 24 * (1 - k)
        for dx, al in ((-7, 0.35), (7, 0.35)):
            _face(p, face, cx + dx + jitter * 2, cy, w * 0.5, al * k)
        _face(p, face, cx + jitter, cy, w * 0.5, k)
        p.fillRect(QRectF(0, (t * h * 0.7) % h, w, 3), _c(main, 0.7))
        _caption(p, "ultron", w, h, k, line, sub="#ff9a9a")
    for y in range(0, int(h), 4):
        p.fillRect(QRectF(0, y, w, 1), _c("#000000", 0.35))


def _friday(p, t, w, h, cx, cy, face, line, main, second, switch_at):
    p.fillRect(QRectF(0, 0, w, h), _c("#140a02", _out(t / 0.4)))
    for i in range(-6, 14):                                    # hazard tape rolling
        x = i * 44 + (t * 60) % 44
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(main, 0.85))
        for y in (0.0, h - 22):
            p.drawPolygon(QPolygonF([QPointF(x, y), QPointF(x + 20, y), QPointF(x, y + 22), QPointF(x - 20, y + 22)]))
    drop = _clamp(t / 1.0)
    swing = math.sin(t * 6) * 14 * max(0.0, 1 - t / 2.6)
    bw, bh = w * 0.66, h * 0.62
    top = -bh + (h * 0.17 + bh) * _out(drop)
    p.save()
    p.translate(cx, top - h * 0.1)
    p.rotate(swing * 0.5)
    p.setPen(QPen(_c(second), 3))
    p.drawLine(QPointF(0, -h), QPointF(0, h * 0.1))
    card = QRectF(-bw / 2, h * 0.1, bw, bh)
    p.setBrush(_c("#fff6e2"))
    p.drawRoundedRect(card, 18, 18)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_c(main))
    p.drawRoundedRect(QRectF(card.x(), card.y(), bw, bh * 0.14), 18, 18)
    _text(p, QRectF(card.x(), card.y(), bw, bh * 0.14), "ON DUTY", bw * 0.08, _c("#2a1400"), spacing=4)
    _glow(p, 0, card.y() + bh * 0.4, bw * 0.36, main, 0.7)
    _face(p, face, 0, card.y() + bh * 0.4, bw * 0.55)
    _text(p, QRectF(card.x(), card.y() + bh * 0.66, bw, bh * 0.14), NAMES["friday"], bw * 0.14, _c("#2a1400"), spacing=3)
    for i in range(34):                                        # barcode
        p.fillRect(QRectF(card.x() + bw * 0.14 + i * bw * 0.0215, card.y() + bh * 0.85,
                          1 + (i * 7) % 3, bh * 0.08), _c("#2a1400"))
    p.restore()
    k = _clamp((t - switch_at - 0.4) / 0.4)
    _text(p, QRectF(w * 0.08, h * 0.86, w * 0.84, h * 0.08), line, w * 0.042, _c("#ffd9a0", k), bold=False)


def _nova(p, t, w, h, cx, cy, face, line, main, second, switch_at):
    p.fillRect(QRectF(0, 0, w, h), _c("#180622", _out(t / 0.4)))
    for i in range(40):                                        # polka dots drifting
        x, y = (i * 83) % w, (i * 137 + t * 30) % h
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c((main, second, "#ffe45c")[i % 3], 0.35))
        p.drawEllipse(QPointF(x, y), 3 + i % 4, 3 + i % 4)
    rad = w * 0.24
    since = t - switch_at
    if since < 0:                                              # the capsule rattles harder and harder
        p.save()
        p.translate(cx, cy)
        p.rotate(math.sin(t * (14 + t * 22)) * 16 * _clamp(t / switch_at))
        p.setPen(QPen(_c("#ffffff"), 4))
        p.setBrush(_c(main))
        p.drawPie(QRectF(-rad, -rad, rad * 2, rad * 2), 0, 180 * 16)
        p.setBrush(_c("#f3f0ff"))
        p.drawPie(QRectF(-rad, -rad, rad * 2, rad * 2), 180 * 16, 180 * 16)
        p.restore()
        _text(p, QRectF(0, cy + rad * 1.4, w, 30), "running a check…", w * 0.045, _c("#ffffff", 0.8), False)
    else:
        s = _out(since / 0.6)
        for half, dy, col in ((0, -1, main), (180, 1, "#f3f0ff")):     # it splits
            p.save()
            p.translate(cx + dy * s * w * 0.3, cy + dy * s * h * 0.45)
            p.rotate(dy * s * 220)
            p.setPen(QPen(_c("#ffffff", 1 - s), 4))
            p.setBrush(_c(col, 1 - s * 0.7))
            p.drawPie(QRectF(-rad, -rad, rad * 2, rad * 2), half * 16, 180 * 16)
            p.restore()
        for i in range(12):
            a = i * math.tau / 12
            d = _out(since / 0.7) * w * 0.45
            p.setPen(QPen(_c((main, second, "#ffe45c")[i % 3], 1 - _clamp(since / 0.9)), 4))
            p.drawLine(QPointF(cx + math.cos(a) * d * 0.6, cy + math.sin(a) * d * 0.6),
                       QPointF(cx + math.cos(a) * d, cy + math.sin(a) * d))
        hop = -abs(math.sin(since * 7)) * h * 0.08 * max(0.0, 1 - since / 1.4)
        _face(p, face, cx, cy + hop, w * 0.5 * min(1.0, 0.3 + _out(since / 0.35)))
        _caption(p, "nova", w, h, _clamp(since / 0.5), line, sub="#ffc9f6")


def _duo(p, t, w, h, cx, cy, face, line, main, second, switch_at):
    from gui import duo_faces
    p.fillRect(QRectF(0, 0, w, h), _c("#a8300c", _out(t / 0.4)))
    ew, eh = w * 0.78, w * 0.5
    y = h * 0.67 + (1 - _out(t / 0.6)) * h
    env = QRectF(cx - ew / 2, y - eh / 2, ew, eh)
    opened = _clamp((t - 0.7) / 0.6)
    since = t - switch_at
    p.setPen(QPen(_c("#ffc21a"), 2.5))
    p.setBrush(_c("#8e1426"))
    p.drawRoundedRect(env, 10, 10)
    flap = env.top() + eh * 0.55 * (1 - 2 * opened)            # the flap lifts
    p.setBrush(_c("#b41e33"))
    p.drawPolygon(QPolygonF([env.topLeft(), env.topRight(), QPointF(cx, flap)]))
    rise = _out((t - 1.0) / 0.7)
    if rise > 0:                                               # the letter slides up with them on it
        card = QRectF(cx - ew * 0.42, env.top() - rise * w * 0.52, ew * 0.84, w * 0.55)
        p.setBrush(_c("#fff3df"))
        p.drawRoundedRect(card, 14, 14)
        lean = math.sin(t * 2.4) * 3
        for x, angle, draw, size in ((cx - w * 0.13, 7 + lean, duo_faces.axiom, 0.12),
                                     (cx + w * 0.13, -9 - lean, duo_faces.ember, 0.11)):
            p.save()
            p.translate(x, card.center().y())
            p.rotate(angle)
            draw(p, 0, 0, w * size, t)
            p.restore()
    front = QPainterPath(env.bottomLeft())                     # the envelope's front, over the letter
    front.lineTo(cx, y + eh * 0.02)
    front.lineTo(env.bottomRight())
    front.closeSubpath()
    p.setPen(QPen(_c("#ffc21a"), 2.5))
    p.setBrush(_c("#a3182c"))
    p.drawPath(front)
    seal = 1 - opened
    if seal > 0:
        p.setBrush(_c("#ffc21a", seal))
        p.drawPath(_heart(cx, y + eh * 0.02, w * 0.055))
    for i in range(16):
        s = (t * (0.25 + (i % 5) * 0.05) + i * 0.173) % 1.0
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_c(main if i % 2 else second, max(0.0, _clamp(since / 0.4)) * (1 - s)))
        p.drawPath(_heart((i * 71) % w + math.sin(t * 2 + i) * 9, h * (1 - s), 5 + i % 4 * 2))
    k = _clamp(since / 0.5)
    if k > 0:
        _text(p, QRectF(0, h * 0.06, w, h * 0.09), NAMES["duo"], w * 0.075, _c("#ffd95a", k), spacing=2)
        _text(p, QRectF(w * 0.08, h * 0.86, w * 0.84, h * 0.09), line, w * 0.042, _c("#ffd9d9", k), bold=False)


def _spidey(p, t, w, h, cx, cy, face, line, main, second, switch_at):
    from gui import spidey_art
    p.fillRect(QRectF(0, 0, w, h), _c("#07103a", _out(t / 0.4)))
    spidey_art.web(p, cx, cy, h * 0.75, -math.pi / 2, math.tau, "#ffffff", 0.5, _clamp(t / 1.0), 12, 9)
    drop = _clamp((t - 0.5) / 0.8)
    y = cy - (1 - drop) ** 2 * h * 0.7 + math.sin(max(0.0, t - 1.3) * 8) * 22 * max(0.0, 1 - (t - 1.3) / 1.4)
    flip = _clamp((t - 1.6) / 0.5)
    p.setPen(QPen(_c("#ffffff", 0.9), 2.5))
    p.drawLine(QPointF(cx, 0), QPointF(cx, y - w * 0.2))
    p.save()
    p.translate(cx, y)
    p.rotate(180 * (1 - flip * flip * (3 - 2 * flip)))
    spidey_art.face(p, 0, 0, w * 0.2, t, 0.3 if t > 2.1 else 0.1)
    p.restore()
    k = _clamp((t - switch_at - 0.5) / 0.4)
    if k > 0:
        _caption(p, "spidey", w, h, k, line, sub="#b9ccff")


ACTS = {"spidey": _spidey, "jarvis": _jarvis, "ultron": _ultron, "friday": _friday, "nova": _nova, "duo": _duo}


def paint(p: QPainter, kind: str, t: float, w: float, h: float, switch_at: float, total: float,
          face: QPixmap | None = None, line: str = "") -> None:
    k = cinema.kind_of(kind)
    _, main, second, _, _ = cinema.SHOWS[k]
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
    p.save()
    p.setOpacity(1.0 - _out((t - (total - 0.45)) / 0.45))
    ACTS[k](p, t, w, h, w / 2, h * 0.42, face, line, main, second, switch_at)
    p.restore()
