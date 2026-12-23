"""Mini Roamie: the assistant shrunk to a little chat box or a bubble.

Typing here is the same conversation as the main window. Two switches: whether it speaks,
and whether it can see the screen. Seeing is silent: it only talks about it when asked.
"""
from __future__ import annotations

import math
import sys
import time

from PyQt6.QtCore import QEasingCurve, QPoint, QPointF, QRect, QRectF, Qt, QTimer, QVariantAnimation, pyqtSignal
from PyQt6.QtGui import (QBrush, QColor, QConicalGradient, QGuiApplication, QIcon, QKeySequence, QLinearGradient, QPainter,
                         QPainterPath, QPen, QPixmap, QRadialGradient, QShortcut)
from PyQt6.QtWidgets import (QColorDialog, QGraphicsOpacityEffect, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton,
                             QScrollArea, QVBoxLayout, QWidget)

from memory.config_manager import get_plugin_config, save_plugin_config

BOX, BUBBLE = (370, 560), (96, 96)
QUICK = (("👁 My screen", "What's on my screen right now?"), ("🧠 Quiz me", "Quiz me with flashcards."),
         ("📖 Read screen", ""), ("✨ Surprise", "Surprise me with something cool."))
SEEING = "#4ade80"


class Orb(QWidget):
    """The little one: your Roamie, bobbing, hopping when pointed at. A light if there is no picture."""

    def __init__(self, size: int):
        super().__init__()
        self.color, self.busy, self.seeing = QColor("#3fd0ff"), False, False
        self.face: QPixmap | None = None
        self.hover = False
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def set_face(self, path) -> None:
        pic = QPixmap(str(path)) if path else QPixmap()
        self.face = None if pic.isNull() else pic
        self.update()

    def _paint_face(self, p: QPainter) -> None:
        t, w, h = time.monotonic(), self.width(), self.height()
        hop = abs(math.sin(t * 7)) if self.hover or self.busy else 0.0
        bob = math.sin(t * 2.2) * h * 0.035 - hop * h * 0.09
        squish = 1.0 + 0.035 * math.sin(t * 4.4) - (0.08 if hop and hop < 0.25 else 0.0)
        side = w * (1.04 if self.hover else 0.96)
        glow = QRadialGradient(QPointF(w / 2, h / 2), w / 2)
        tint = QColor(self.color)
        tint.setAlpha(95)
        glow.setColorAt(0.3, tint)
        tint.setAlpha(1)                      # not zero: the whole circle stays clickable
        glow.setColorAt(1.0, tint)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(glow)
        p.drawEllipse(QRectF(0, 0, w, h))
        shade = QColor(0, 0, 0, int(70 + 30 * hop))
        p.setBrush(shade)                     # a little shadow under its feet
        p.drawEllipse(QPointF(w / 2, h * 0.9), w * (0.24 - hop * 0.06), h * 0.045)
        p.save()
        p.translate(w / 2, h / 2 + bob)
        p.rotate(math.sin(t * 1.3) * (7 if self.hover else 3))
        p.scale(2 - squish, squish)
        p.drawPixmap(QRectF(-side / 2, -side / 2, side, side), self.face, QRectF(self.face.rect()))
        p.restore()
        if self.hover:                        # it is pleased to be noticed
            u = (t * 0.9) % 1
            p.setPen(QColor(255, 120, 165, int(255 * (1 - u))))
            f = p.font()
            f.setPixelSize(max(9, int(w * 0.17)))
            p.setFont(f)
            p.drawText(QPointF(w * 0.74, h * (0.36 - u * 0.28)), "♥")

    def _paint_seeing(self, p: QPainter) -> None:
        if self.seeing:                       # always visible while it can see
            d = max(4.0, self.width() * 0.08)
            p.setPen(QPen(QColor("#08130c"), 2))
            p.setBrush(QColor(SEEING))
            p.drawEllipse(QPointF(self.width() - d - 3, self.height() - d - 3), d, d)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        if self.face is not None:
            self._paint_face(p)
            self._paint_seeing(p)
            return
        t, c = time.monotonic(), QPointF(self.width() / 2, self.height() / 2)
        r = self.width() / 2 - 4
        breathe = 0.5 + 0.5 * math.sin(t * (6 if self.busy else 1.8))
        halo = QRadialGradient(c, r + 4)
        tint = QColor(self.color)
        tint.setAlpha(int(70 + 80 * breathe))
        halo.setColorAt(0.55, tint)
        tint.setAlpha(0)
        halo.setColorAt(1.0, tint)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(halo)
        p.drawEllipse(c, r + 4, r + 4)
        core = QRadialGradient(QPointF(c.x() - r * 0.2, c.y() - r * 0.25), r * 0.95)
        core.setColorAt(0, QColor("#ffffff"))
        core.setColorAt(0.45, self.color)
        core.setColorAt(1, self.color.darker(330))
        p.setBrush(core)
        p.drawEllipse(c, r * 0.68, r * 0.68)
        p.setBrush(Qt.BrushStyle.NoBrush)
        ring = QRectF(c.x() - r * 0.9, c.y() - r * 0.9, r * 1.8, r * 1.8)
        spin = int((t * (260 if self.busy else 50)) % 360) * 16
        pen = QPen(self.color, max(1.5, r * 0.08))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        for start in (0, 180):
            p.drawArc(ring, spin + start * 16, 100 * 16)
        self._paint_seeing(p)


class Card(QWidget):
    """The chat's backdrop: deep glass, two slow coloured lights, drifting sparks and a light running round the edge."""

    def __init__(self):
        super().__init__()
        self.color, self.busy = QColor("#3fd0ff"), False
        self.back: str = ""                           # a background the user picked, "" = the usual navy
        self.ripples: list[tuple[float, QPointF]] = []
        self.party_until = 0.0

    def ripple(self, at: QPointF) -> None:
        self.ripples = self.ripples[-5:] + [(time.monotonic(), at)]

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        t, w, h = time.monotonic(), self.width(), self.height()
        box = QRectF(1.5, 1.5, w - 3, h - 3)
        shape = QPainterPath()
        shape.addRoundedRect(box, 26, 26)
        back = QLinearGradient(0, 0, w, h)
        back.setColorAt(0, QColor(self.back).lighter(125) if self.back else QColor("#111a31"))
        back.setColorAt(1, QColor(self.back).darker(160) if self.back else QColor("#070910"))
        p.fillPath(shape, back)
        p.setClipPath(shape)
        other = QColor.fromHsv((max(0, self.color.hue()) + 70) % 360, 190, 255)
        for i, tint in enumerate((QColor(self.color), other)):
            spot = QPointF(w * (0.5 + 0.45 * math.sin(t * 0.31 + i * 3.1)),
                           h * (0.18 + 0.64 * i + 0.1 * math.cos(t * 0.43 + i)))
            glow = QRadialGradient(spot, w * 0.75)
            tint.setAlpha(70 if self.busy else 46)
            glow.setColorAt(0, tint)
            tint.setAlpha(0)
            glow.setColorAt(1, tint)
            p.fillRect(self.rect(), glow)
        p.setPen(Qt.PenStyle.NoPen)
        for i in range(16):                                  # sparks rising
            u = (t * (0.025 + (i % 5) * 0.008) + i * 0.137) % 1
            spark = QColor(self.color)
            spark.setAlpha(int(110 * math.sin(u * math.pi)))
            p.setBrush(spark)
            p.drawEllipse(QPointF((i * 67 + 23) % w + math.sin(t + i) * 7, h * (1 - u)), 1.6, 1.6)
        fine = QColor(self.color)                             # a fine dot grid a wave of light runs over
        wave = (t * 0.22) % 1.6 - 0.3
        for gy in range(14, h, 18):
            near = max(0.0, 1 - abs(gy / h - wave) * 7)
            fine.setAlpha(int(22 + 110 * near))
            p.setBrush(fine)
            for gx in range(14, w, 18):
                p.drawEllipse(QPointF(gx, gy), 0.9 + near * 0.7, 0.9 + near * 0.7)
        level = 1.0 if self.busy else 0.22                    # a soft voice wave along the bottom
        for i, (speed, alpha) in enumerate(((2.2, 70), (-3.1, 45), (1.4, 30))):
            wavepath = QPainterPath(QPointF(0, h))
            for x in range(0, w + 8, 8):
                wavepath.lineTo(x, h - 10 - i * 4 - math.sin(x * 0.028 + t * speed + i) * 9 * level
                                * math.sin(math.pi * x / max(1, w)))
            wavepath.lineTo(w, h)
            fill = QColor(self.color)
            fill.setAlpha(alpha)
            p.setBrush(fill)
            p.drawPath(wavepath)
        for born, at in self.ripples:
            u = (t - born) / 0.7
            if u < 1:
                ring = QColor(self.color)
                ring.setAlpha(int(170 * (1 - u)))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.setPen(QPen(ring, 2))
                p.drawEllipse(at, 10 + 90 * u, 10 + 90 * u)
        if t < self.party_until:                             # you poked the little one
            left = self.party_until - t
            for i in range(26):
                a, far = i * 2.4, (1.6 - left) * (60 + (i % 5) * 34)
                bit = QColor.fromHsv((i * 41) % 360, 190, 255, int(255 * min(1.0, left)))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(bit)
                p.drawEllipse(QPointF(46 + math.cos(a) * far, 46 + math.sin(a) * far), 3.4, 3.4)
        p.setClipping(False)
        edge = QConicalGradient(QPointF(w / 2, h / 2), -(t * (150 if self.busy else 45)) % 360)
        bright, dim = QColor(self.color), QColor(self.color)
        dim.setAlpha(55)
        for stop, c in ((0.0, bright), (0.16, dim), (0.5, other), (0.66, dim), (1.0, bright)):
            edge.setColorAt(stop, c)
        p.setBrush(Qt.BrushStyle.NoBrush)
        halo = QColor(self.color)                             # a breathing halo under the running light
        halo.setAlpha(int(34 + 26 * (0.5 + 0.5 * math.sin(t * (5 if self.busy else 1.6)))))
        p.setPen(QPen(halo, 7))
        p.drawPath(shape)
        p.setPen(QPen(QBrush(edge), 2.4))
        p.drawPath(shape)


class Dots(QWidget):
    """Three hopping dots while it thinks."""

    def __init__(self):
        super().__init__()
        self.color = QColor("#3fd0ff")
        self.setFixedSize(64, 24)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#151d2e"))
        p.drawRoundedRect(QRectF(self.rect()), 12, 12)
        for i in range(3):
            up = max(0.0, math.sin(time.monotonic() * 7 - i * 0.9))
            p.setBrush(self.color)
            p.drawEllipse(QPointF(18 + i * 14, 14 - up * 6), 3.6, 3.6)


class MiniChat(QWidget):
    asked = pyqtSignal(str)
    notes_wanted = pyqtSignal(str)                # "" = read the screen; otherwise notes about this text
    mode_wanted = pyqtSignal(str)                 # "full" | "small" | "bubble"
    speak_wanted = pyqtSignal(bool)
    watch_wanted = pyqtSignal(bool)
    cheer_wanted = pyqtSignal(bool)               # say "enjoy watching" when a video starts

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.name, self.color = "JARVIS", "#3fd0ff"
        self.usual, self.custom = self.color, {}     # the assistant's color, and what the user picked
        self.mode = "small"
        self._lines: list[str] = []
        self._sent: list[str] = []
        self._recall = 0
        self._actions: QWidget | None = None
        self._pokes = 0
        self._drag: QPoint | None = None
        self._pressed_at = QPoint()
        self._busy_until = 0.0
        self._ghost: QPixmap | None = None        # picture of the card while it grows or shrinks
        self._grow = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(240)
        self._anim.valueChanged.connect(self._on_grow)
        self._anim.finished.connect(self._grown)
        self._after = None

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.card = Card()
        self.card.setObjectName("card")
        root.addWidget(self.card)
        box = QVBoxLayout(self.card)
        box.setContentsMargins(14, 14, 14, 14)
        box.setSpacing(10)

        head = QHBoxLayout()
        self.orb = Orb(54)
        head.addWidget(self.orb)
        names = QVBoxLayout()
        names.setSpacing(0)
        self.title = QLabel(self.name)
        self.status = QLabel("")
        self.status.setObjectName("status")
        names.addWidget(self.title)
        names.addWidget(self.status)
        head.addLayout(names)
        head.addStretch()
        for text, mode, tip in (("—", "bubble", "Shrink to a bubble  [Esc]"), ("⛶", "full", "Full window  [Ctrl+Shift+M]")):
            b = QPushButton(text)
            b.setObjectName("round")
            b.setFixedSize(30, 30)
            b.setToolTip(tip)
            b.clicked.connect(lambda _=False, m=mode: self.mode_wanted.emit(m))
            head.addWidget(b)
        paint = QPushButton("🎨")
        paint.setObjectName("round")
        paint.setFixedSize(30, 30)
        paint.setToolTip("Change this window's colors")
        paint.clicked.connect(lambda: self._color_menu(paint))
        head.insertWidget(head.count() - 2, paint)
        box.addLayout(head)

        switches = QHBoxLayout()
        self.speak_btn, self.watch_btn = QPushButton(), QPushButton()
        for b, signal, tip in ((self.speak_btn, self.speak_wanted, "Answer out loud, or in text only"),
                               (self.watch_btn, self.watch_wanted, "Let it see your screen. It only talks about it when you ask.")):
            b.setObjectName("chip")
            b.setCheckable(True)
            b.setToolTip(tip)
            b.clicked.connect(lambda on, s=signal: s.emit(bool(on)))
            switches.addWidget(b)
        box.addLayout(switches)
        self.cheer_btn = QPushButton()
        self.cheer_btn.setObjectName("chip")
        self.cheer_btn.setCheckable(True)
        self.cheer_btn.setToolTip("When a video goes full screen: greet you first, or disappear fully")
        self.cheer_btn.clicked.connect(lambda on: self.cheer_wanted.emit(bool(on)))
        box.addWidget(self.cheer_btn)
        self.set_cheer(False)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setObjectName("inner")
        self.messages = QVBoxLayout(inner)
        self.messages.setContentsMargins(0, 0, 2, 0)
        self.messages.setSpacing(8)
        self.messages.addStretch()
        self.scroll.setWidget(inner)
        self.scroll.verticalScrollBar().rangeChanged.connect(
            lambda _lo, hi: self.scroll.verticalScrollBar().setValue(hi))
        box.addWidget(self.scroll, 1)

        self.dots = Dots()
        self.dots.hide()
        box.addWidget(self.dots)

        quick = QGridLayout()
        quick.setSpacing(6)
        for i, (label, ask) in enumerate(QUICK):
            b = QPushButton(label)
            b.setObjectName("quick")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, a=ask: self._send_text(a) if a else self.notes_wanted.emit(""))
            quick.addWidget(b, i // 2, i % 2)
        box.addLayout(quick)

        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Ask anything…")
        self.input.setFixedHeight(38)
        self.input.returnPressed.connect(self._send)
        for key, step in (("Up", -1), ("Down", 1)):      # bring back what you typed before
            QShortcut(QKeySequence(key), self.input, activated=lambda s=step: self._history(s),
                      context=Qt.ShortcutContext.WidgetShortcut)
        send = QPushButton("➤")
        send.setObjectName("send")
        send.setFixedSize(38, 38)
        send.clicked.connect(self._send)
        row.addWidget(self.input)
        row.addWidget(send)
        box.addLayout(row)

        self._scene = None
        self.bubble_orb = Orb(BUBBLE[0])
        self.bubble_orb.setParent(self)
        self.bubble_orb.hide()
        self.set_toggles(False, False)
        self._style()
        QShortcut(QKeySequence("Escape"), self, activated=lambda: self.mode_wanted.emit("bubble"))
        self._tick = QTimer(self)
        self._tick.timeout.connect(self._animate)
        self._tick.start(50)

    # ── the user's own colors ──
    SWATCHES = (("Ice blue", "#3fd0ff"), ("Red", "#ff3b4e"), ("Orange", "#ffa22e"), ("Gold", "#ffd23f"),
                ("Green", "#37e28b"), ("Purple", "#b46bff"), ("Pink", "#ff6ec7"), ("White", "#f4f7ff"))
    BACKS = (("Midnight", "#0d1326"), ("Black", "#08080a"), ("Wine", "#2a0b14"), ("Forest", "#0b2318"),
             ("Grape", "#1f0f33"), ("Ocean", "#07263a"), ("Slate", "#2a2f3a"), ("Snow", "#eef1f8"))
    TEXTS = (("White", "#ffffff"), ("Black", "#10141f"), ("Sky", "#bfe6ff"), ("Cream", "#fff0cf"),
             ("Mint", "#c9ffe0"), ("Rose", "#ffd3e8"))

    def _color_menu(self, button: QWidget) -> None:
        menu = QMenu()
        menu.setStyleSheet("QMenu{background:#10172a;color:#e9eefb;border:1px solid #2b3858;padding:5px;} "
                           "QMenu::item{padding:6px 22px;border-radius:6px;} QMenu::item:selected{background:#27324c;}")
        for part, title, choices in (("accent", "Main color", self.SWATCHES), ("back", "Background", self.BACKS),
                                     ("text", "Text", self.TEXTS)):
            sub = menu.addMenu(title)
            sub.setStyleSheet(menu.styleSheet())
            for label, value in choices:
                dot = QPixmap(14, 14)
                dot.fill(QColor(value))
                sub.addAction(QIcon(dot), label, lambda p=part, v=value: self.paint_with(p, v))
            sub.addSeparator()
            sub.addAction("Any color…", lambda p=part, t=title: self._any_color(p, t))
            sub.addAction("Back to normal", lambda p=part: self.paint_with(p, ""))
        menu.addSeparator()
        menu.addAction(f"Reset all of {self.name}'s colors", lambda: self.paint_with("", ""))
        menu.exec(button.mapToGlobal(QPoint(0, button.height() + 4)))

    def _any_color(self, part: str, title: str) -> None:
        now = self.custom.get(part) or (self.color if part == "accent" else "#10172a")
        box = QColorDialog(QColor(now))            # no parent: our stylesheet would repaint it
        box.setWindowTitle(f"{title} for {self.name}")
        box.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        if box.exec():
            self.paint_with(part, box.selectedColor().name())

    def paint_with(self, part: str, value: str) -> None:
        """Remember one color for whoever is on ("" = the usual one; no part = all of them)."""
        mine = dict(self.custom)
        if not part:
            mine = {}
        elif value:
            mine[part] = value
        else:
            mine.pop(part, None)
        try:
            save_plugin_config("mini_colors", {self.name.lower(): mine})
        except Exception as e:
            print(f"[Mini] could not save the color: {e}")
        self.custom = mine
        self._apply_colors()

    def _apply_colors(self) -> None:
        self.color = self.custom.get("accent") or self.usual
        self.card.back = self.custom.get("back", "")
        self.title.setStyleSheet(f"color:{self.color};font-size:16px;font-weight:700;")
        self.orb.color = self.bubble_orb.color = QColor(self.color)
        self.card.color = self.dots.color = QColor(self.color)
        self._style()
        self.card.update()

    def _style(self) -> None:
        c = QColor(self.color)
        soft = f"rgba({c.red()},{c.green()},{c.blue()},"
        back, chosen = self.custom.get("back", ""), self.custom.get("text", "")
        light = bool(back) and QColor(back).lightness() > 140     # pale background: write in dark ink
        text = chosen or ("#10141f" if light else "#e9eefb")
        faint = chosen or ("#4a5368" if light else "#7f8cab")

        def tone(usual: str, step: int) -> str:
            """A panel color: the usual navy, or a shade of the picked background."""
            if not back:
                return usual
            base = QColor(back)
            if light:
                return base.darker(100 + step // 3).name()
            return QColor.fromHsv(max(0, base.hsvHue()), base.hsvSaturation(),
                                  min(255, base.value() + step)).name()
        self.setStyleSheet(
            "QWidget#inner,QScrollArea{background:transparent;border:none;} "
            "QScrollBar:vertical{background:transparent;width:6px;} "
            "QScrollBar::handle:vertical{background:" + tone("#2b3650", 60) + ";border-radius:3px;min-height:24px;} "
            "QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;} "
            f"QLabel{{color:{text};}} QLabel#status{{color:{faint};font-size:11px;}} "
            f"QLabel#mine{{background:{soft}55);border:1px solid {soft}110);border-radius:14px;padding:8px 12px;}} "
            f"QLabel#theirs{{background:{tone('rgba(24,33,54,235)', 26)};border:1px solid {tone('#2b3858', 55)};border-left:3px solid {self.color};border-radius:14px;padding:8px 12px;}} "
            f"QPushButton#quick{{background:{tone('rgba(18,26,44,210)', 18)};color:{chosen or (text if back else '#cdd8f5')};border:1px solid {tone('#273454', 50)};border-radius:12px;padding:6px 4px;font-size:12px;}} "
            f"QPushButton#quick:hover{{background:{soft}60);color:#ffffff;border-color:{self.color};}} "
            "QLabel#note{color:#ff9b9b;font-size:11px;padding:2px 6px;} "
            f"QPushButton#round{{background:{tone('#141b2a', 20)};color:{chosen or (text if back else '#c3cee8')};border:1px solid {tone('#232e47', 45)};border-radius:15px;}} "
            f"QPushButton#round:hover{{border-color:{self.color};}} "
            f"QPushButton#chip{{background:{tone('#121927', 16)};color:{faint if (back or chosen) else '#8593b3'};border:1px solid {tone('#232e47', 45)};border-radius:13px;padding:5px 10px;}} "
            f"QPushButton#chip:checked{{background:{soft}45);color:{text};border-color:{self.color};}} "
            f"QLineEdit{{background:{tone('#121a2a', 20)};color:{chosen or (text if back else '#ffffff')};border:1px solid {tone('#27324c', 50)};border-radius:18px;padding:0 14px;}} "
            f"QLineEdit:focus{{border-color:{self.color};}} "
            "QPushButton#send{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #ffffff,"
            f"stop:0.45 {self.color},stop:1 {c.darker(170).name()});color:#07101c;border:none;border-radius:19px;font-size:15px;}}")

    # ── state ──
    def set_assistant(self, name: str, color: str) -> None:
        self.name, self.usual = name or "JARVIS", color or "#3fd0ff"
        self.title.setText(self.name)
        try:
            self.custom = dict(get_plugin_config("mini_colors").get(self.name.lower()) or {})
        except Exception:
            self.custom = {}
        self._apply_colors()

    def set_face(self, path) -> None:
        self.orb.set_face(path)
        self.bubble_orb.set_face(path)

    def play_scene(self, kind: str, face, on_switch, line: str = "") -> None:
        """The arrival scene. From the bubble it opens up, plays, and shrinks back."""
        from gui.mini_scene import MiniScene
        was_bubble = self.mode == "bubble"
        if self._ghost is not None:
            self._anim.stop()
            self._grown()
        if was_bubble:
            self._place("small")
        if self._scene is not None:
            self._scene.hide()
            self._scene.deleteLater()
        scene = self._scene = MiniScene(self, kind, QPixmap(str(face)) if face else None)
        if line:
            scene.line = line
        scene.switched.connect(on_switch)

        def done():
            if self._scene is scene:
                self._scene = None
                if was_bubble and self.mode == "small":
                    self.show_mode("bubble")
        scene.finished.connect(done)
        scene.start()

    def set_cheer(self, on: bool) -> None:
        self.cheer_btn.setChecked(on)
        self.cheer_btn.setText("🍿  Videos: say enjoy watching" if on else "🤫  Videos: disappear fully")

    def set_toggles(self, speak: bool, watch: bool) -> None:
        self.speak_btn.setChecked(speak)
        self.speak_btn.setText("🔊  Voice on" if speak else "🔇  Text only")
        self.watch_btn.setChecked(watch)
        self.watch_btn.setText("👁  Seeing screen" if watch else "🚫  Screen off")
        self.orb.seeing = self.bubble_orb.seeing = watch
        self.update()

    def _status_text(self) -> str:
        if time.monotonic() < self._busy_until:
            return "thinking…"
        return "watching your screen quietly" if self.orb.seeing else "ready"

    def _animate(self) -> None:
        if not self.isVisible():
            return
        busy = time.monotonic() < self._busy_until
        self.orb.busy = self.bubble_orb.busy = busy
        if time.monotonic() >= getattr(self, "_poked_until", 0.0):
            self.status.setText(self._status_text())
        self.orb.hover = self.orb.underMouse()
        self.bubble_orb.hover = self.mode == "bubble" and self.underMouse()
        (self.bubble_orb if self.mode == "bubble" else self.orb).update()
        if self.mode != "bubble" and self._ghost is None:
            self.card.busy = busy
            self.card.update()
            self.dots.setVisible(busy)
            self.dots.update()
        near = self.underMouse() or (self.mode != "bubble" and self.isActiveWindow())
        self.setWindowOpacity(1.0 if near or busy else 0.9 if self.mode == "bubble" else 0.94)

    # ── conversation ──
    def feed(self, line: str) -> None:
        """One line of the app's log: keep what was said and anything that went wrong."""
        t = str(line or "")
        who, _, text = t.partition(":")
        if who == "You":
            kind = "mine"
        elif who.lower() == self.name.lower():
            kind = "theirs"
        elif who == "ERR" or "not connected" in t or "I'm asleep" in t:
            kind = "note"
        else:
            return
        text = text.strip()
        if kind == "mine" and self._lines and self._lines[-1] == "mine:" + text:
            return                                        # the echo of what was just typed here
        self._lines.append(f"{kind}:{text}")
        del self._lines[:-40]
        if kind != "mine":
            self._busy_until = 0.0
        label = QLabel(text)
        label.setObjectName(kind)
        label.setTextFormat(Qt.TextFormat.PlainText)
        label.setWordWrap(True)
        label.setMaximumWidth(262)
        label.ensurePolished()
        label.setMinimumWidth(min(262, label.fontMetrics().horizontalAdvance(text) + 46))   # no narrow columns
        label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        row = QWidget()
        row.setObjectName("inner")
        line_box = QHBoxLayout(row)
        line_box.setContentsMargins(0, 0, 0, 0)
        if kind == "mine":
            line_box.addStretch()
        line_box.addWidget(label)
        if kind != "mine":
            line_box.addStretch()
        self.messages.addWidget(row)
        self._arrive(row)
        if kind == "theirs":
            self._offer(text)
        while self.messages.count() > 41:                 # the stretch plus forty messages
            old = self.messages.takeAt(1).widget()
            if old:
                old.deleteLater()

    def _offer(self, answer: str) -> None:
        """One-tap things to do with the latest answer."""
        if self._actions is not None:
            self._actions.hide()
            self._actions.deleteLater()
        self._actions = row = QWidget()
        row.setObjectName("inner")
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(5)
        for label, do in (("📋 Copy", lambda: QGuiApplication.clipboard().setText(answer)),
                          ("🔍 More", lambda: self._send_text("Tell me more about that.")),
                          ("🗺 Draw it", lambda: self.notes_wanted.emit(answer))):
            b = QPushButton(label)
            b.setObjectName("quick")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=False, d=do, bb=None: d())
            if label.endswith("Copy"):
                b.clicked.connect(lambda _=False, bb=b: bb.setText("✓ Copied"))
            line.addWidget(b)
        line.addStretch()
        self.messages.addWidget(row)

    def _history(self, step: int) -> None:
        if not self._sent:
            return
        self._recall = max(0, min(len(self._sent), self._recall + step))
        self.input.setText(self._sent[self._recall] if self._recall < len(self._sent) else "")

    def poke(self) -> None:
        """Clicking the little one in the corner."""
        self._pokes += 1
        self.card.party_until = time.monotonic() + 1.5
        self.orb.hover = True
        self.status.setText(("hehe!", "that tickles ✨", "again? okay!", "I like you too 💙")[self._pokes % 4])
        self._poked_until = time.monotonic() + 1.8

    def _arrive(self, row: QWidget) -> None:
        """A new message fades and slides into place."""
        if not self.isVisible():
            return
        fade = QGraphicsOpacityEffect(row)
        fade.setOpacity(0.0)
        row.setGraphicsEffect(fade)
        move = QVariantAnimation(row)
        move.setDuration(280)
        move.setEasingCurve(QEasingCurve.Type.OutCubic)
        move.setStartValue(0.0)
        move.setEndValue(1.0)

        def step(v):
            fade.setOpacity(float(v))
            row.layout().setContentsMargins(0, int(14 * (1 - float(v))), 0, 0)
        move.valueChanged.connect(step)
        move.finished.connect(lambda: row.setGraphicsEffect(None))
        move.start()

    def _send(self) -> None:
        text = self.input.text().strip()
        if text:
            self.input.clear()
            self._send_text(text)

    def _send_text(self, text: str) -> None:
        self._sent = (self._sent + [text])[-20:]
        self._recall = len(self._sent)
        self.feed("You: " + text)
        self._busy_until = time.monotonic() + 25
        self.asked.emit(text)

    # ── size and place ──
    def show_mode(self, mode: str) -> None:
        if self._ghost is not None:
            self._anim.stop()
            self._grown()
        old, first = self.mode, not self.isVisible()
        if mode == "bubble" and old == "small" and not first:
            self._ghost = self._snapshot()        # shrink it down into the little one, then switch
            self.card.hide()
            self._after = lambda: self._place("bubble")
            self._animate_card(1.0, 0.0)
            return
        self._place(mode)
        if mode == "small" and (old == "bubble" or first):
            self.card.ensurePolished()
            self.card.resize(*BOX)
            self.card.layout().activate()
            self._ghost = self._snapshot()        # the chat grows out of the little one
            self.card.hide()
            self._animate_card(0.0, 1.0)

    def _snapshot(self) -> QPixmap:
        """The card as a picture with its rounded corners left see-through."""
        ratio = self.devicePixelRatioF()
        pic = QPixmap(round(self.card.width() * ratio), round(self.card.height() * ratio))
        pic.setDevicePixelRatio(ratio)
        pic.fill(Qt.GlobalColor.transparent)
        self.card.render(pic, QPoint(), flags=QWidget.RenderFlag.DrawChildren)
        return pic

    def _animate_card(self, start: float, end: float) -> None:
        self._grow = start
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic if end else QEasingCurve.Type.InCubic)
        self._anim.setStartValue(start)
        self._anim.setEndValue(end)
        self._anim.start()

    def _on_grow(self, value) -> None:
        self._grow = float(value)
        self.update()

    def _grown(self) -> None:
        if self._ghost is None:
            return
        self._ghost = None
        after, self._after = self._after, None
        if after:
            after()
        else:
            self.card.show()
            self.input.setFocus()
        self.update()

    def paintEvent(self, _):
        if self._ghost is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        k = 0.2 + 0.8 * self._grow
        p.setOpacity(min(1.0, 0.15 + self._grow * 1.2))
        w, h = self.width() * k, self.height() * k
        p.drawPixmap(QRectF(self.width() - w, self.height() - h, w, h), self._ghost, QRectF(self._ghost.rect()))

    def _place(self, mode: str) -> None:
        first = not self.isVisible()
        corner = self.geometry().bottomRight()
        self.mode = mode
        w, h = BUBBLE if mode == "bubble" else BOX
        self.card.setVisible(mode != "bubble")
        self.bubble_orb.setVisible(mode == "bubble")
        self.setFixedSize(w, h)
        area = self._area()
        if first:
            self.move(area.right() - w - 24, area.bottom() - h - 24)
        else:
            self.move(self._inside(QPoint(corner.x() - w + 1, corner.y() - h + 1), w, h))
        # the little one never takes the keyboard away from a video or game
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, mode == "bubble")
        self.show()
        self.raise_()
        if mode != "bubble":
            self.activateWindow()
            self.input.setFocus()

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

    # drag anywhere that is not a control; a plain click on the bubble opens it
    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._pressed_at = e.globalPosition().toPoint()
            self._drag = self._pressed_at - self.pos()
            if self.mode != "bubble":
                self.card.ripple(e.position())

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.move(e.globalPosition().toPoint() - self._drag)

    def mouseReleaseEvent(self, e):
        moved = (e.globalPosition().toPoint() - self._pressed_at).manhattanLength()
        self._drag = None
        if self.mode == "bubble" and moved < 6:
            self.mode_wanted.emit("small")
        elif self.mode != "bubble" and moved < 6:
            spot = self.orb.mapFrom(self, e.position().toPoint())
            if self.orb.rect().contains(spot):
                self.poke()


class Toast(QLabel):
    """A short speech bubble above the little one. It never takes focus or clicks."""

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setWordWrap(True)
        self.setFixedWidth(260)

    def say(self, text: str, beside: QRect, color: str) -> None:
        self.setStyleSheet(f"background:#0c111b;color:#eef3ff;border:1px solid {color};border-radius:12px;"
                           "padding:10px 14px;font-size:13px;")
        self.setText(text)
        self.adjustSize()
        self.move(max(0, beside.right() - self.width()), max(0, beside.top() - self.height() - 8))
        self.show()
        self.raise_()


def fullscreen_app() -> bool | None:
    """Windows: is another program covering its whole monitor (a game, a video)?
    None when one of our own windows is in front, so there is nothing to tell."""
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
        if pid.value == os.getpid():
            return None
        if cls.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
            return False

        class Info(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("monitor", wintypes.RECT), ("work", wintypes.RECT),
                        ("flags", wintypes.DWORD)]
        info, rect = Info(), wintypes.RECT()
        info.size = ctypes.sizeof(Info)
        u.GetWindowRect(hwnd, ctypes.byref(rect))
        u.GetMonitorInfoW(wintypes.HANDLE(u.MonitorFromWindow(hwnd, 2)), ctypes.byref(info))
        m = info.monitor
        if u.IsZoomed(hwnd) and u.GetWindowLongW(hwnd, -16) & 0x00C00000 == 0x00C00000:
            return False                        # only maximised: it still has its title bar
        return rect.left <= m.left and rect.top <= m.top and rect.right >= m.right and rect.bottom >= m.bottom
    except Exception:
        return False
