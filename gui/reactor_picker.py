"""gui/reactor_picker.py — choose each assistant's reactor, seeing them all move."""
from __future__ import annotations

import time

from PyQt6.QtCore import QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import (QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QVBoxLayout,
                             QWidget)

from gui import reactors


class Tile(QWidget):
    picked = pyqtSignal(str)

    def __init__(self, design: str, label: str):
        super().__init__()
        self.design, self.label = design, label
        self.who, self.on = "jarvis", False
        self.setMinimumSize(132, 146)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, _):
        self.picked.emit(self.design)

    def enterEvent(self, _):
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        main, pale, _other = reactors.PALETTES[self.who]
        box = QRectF(2, 2, self.width() - 4, self.height() - 4)
        fill = QColor(main)
        fill.setAlpha(46 if self.on else 22 if self.underMouse() else 8)
        edge = QColor(main)
        edge.setAlpha(255 if self.on else 70)
        p.setBrush(fill)
        p.setPen(QPen(edge, 2.6 if self.on else 1))
        p.drawRoundedRect(box, 16, 16)
        t = time.monotonic()
        level = 0.25 + 0.35 * abs(((t * 0.9) % 2) - 1) if (self.on or self.underMouse()) else 0.15
        p.save()
        p.setClipRect(box.adjusted(3, 3, -3, -30))
        r = min(self.width(), self.height() - 30) * 0.30
        if self.design:
            reactors.paint(p, self.design, self.who, self.width() / 2, (self.height() - 26) / 2, r, t, level)
        else:                                  # "as it was": the assistant's own screen
            p.setPen(QColor(pale))
            p.drawText(QRectF(0, 0, self.width(), self.height() - 26), Qt.AlignmentFlag.AlignCenter,
                       "Original\nscreen")
        p.restore()
        p.setPen(QColor(pale))
        p.drawText(QRectF(0, self.height() - 30, self.width(), 24), Qt.AlignmentFlag.AlignCenter,
                   ("✓ " if self.on else "") + self.label)


class ReactorPicker(QWidget):
    changed = pyqtSignal(str, str)             # who, design

    def __init__(self, who: str = "jarvis", parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("Reactors")
        self.setStyleSheet("QWidget{background:#070b14;color:#e9eefb;} QPushButton{background:#111829;"
                           "border:1px solid #27324c;border-radius:14px;padding:7px 18px;}"
                           "QPushButton:checked{background:#24345c;border-color:#6ea8ff;font-weight:700;}")
        self.resize(900, 700)
        self._frame = 0
        self.who = who if who in reactors.PALETTES else "jarvis"
        box = QVBoxLayout(self)
        head = QHBoxLayout()
        self.tabs = {}
        for key, name in reactors.PEOPLE:
            b = QPushButton(name)
            b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=key: self.show_for(k))
            head.addWidget(b)
            self.tabs[key] = b
        head.addStretch()
        box.addLayout(head)
        box.addWidget(QLabel("Click a design. It changes right away, on the main screen and in updates."))
        grid = QGridLayout()
        grid.setSpacing(8)
        self.tiles = [Tile("", "As it was")] + [Tile(k, v[0]) for k, v in reactors.DESIGNS.items()]
        self._grid = grid
        for tile in self.tiles:
            tile.picked.connect(self.pick)
        inner = QWidget()
        inner.setLayout(grid)
        scroll = QScrollArea()                     # still usable on a small laptop screen
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setWidget(inner)
        box.addWidget(scroll, 1)
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._animate)
        self.show_for(self.who)

    def _arrange(self) -> None:
        """This assistant's designs, their own two first, with no gaps."""
        mine = [t for t in self.tiles if self.who in reactors.ONLY.get(t.design, (self.who,))]
        mine.sort(key=lambda t: 0 if not t.design else 1 if t.design in reactors.ONLY else 2)
        for tile in self.tiles:
            self._grid.removeWidget(tile)
            tile.hide()
        for i, tile in enumerate(mine):
            self._grid.addWidget(tile, i // 6, i % 6)
            tile.show()

    def show_for(self, who: str) -> None:
        self.who = who
        self._arrange()
        for key, b in self.tabs.items():
            b.setChecked(key == who)
        for tile in self.tiles:
            tile.who, tile.on = who, tile.design == reactors.chosen(who)
            tile.update()

    def pick(self, design: str) -> None:
        reactors.choose(self.who, design)
        self.show_for(self.who)
        self.changed.emit(self.who, design)

    def _animate(self) -> None:
        # a third of them each time (the chosen and pointed-at ones every time), so it stays smooth
        self._frame += 1
        for i, tile in enumerate(self.tiles):
            if tile.visibleRegion().isEmpty():
                continue
            if tile.on or tile.underMouse() or i % 3 == self._frame % 3:
                tile.update()

    def showEvent(self, e):
        self._tmr.start(50)
        super().showEvent(e)

    def hideEvent(self, e):
        self._tmr.stop()                       # nothing moves while nobody is looking
        super().hideEvent(e)
