"""gui/suit_panel.py — the suit link's little window: connect, disconnect, and the suit's readings."""
from __future__ import annotations

import threading
import time

from PyQt6.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen, QPixmap
from gui.style import TICK_CSS
from PyQt6.QtWidgets import QCheckBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from core import suitlink
from gui import reactors
from gui.style import px_font


def _a(col: str, alpha: float) -> QColor:
    c = QColor(col)
    c.setAlphaF(max(0.0, min(1.0, alpha)))
    return c


class _Readout(QWidget):
    """The painted part: link state, power ring, bars and what is around."""

    def __init__(self):
        super().__init__()
        self.setMinimumSize(400, 330)
        self.who = "jarvis"
        self._power = 0.0

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        main, pale, _other = reactors.PALETTES[self.who]
        w, t = self.width(), time.monotonic()
        st, linked = suitlink.state(), suitlink.linked()
        in_world = bool(st.get("world"))
        title = st.get("suit") or ("No suit on" if in_world else "Suit linked" if linked else
                                   "Looking for the suit" if suitlink.is_on() else "Suit link off")
        line = (suitlink.note if suitlink.is_on() and not linked else
                "" if in_world else "Load a world to begin." if linked else "Press Connect, then play as usual.")
        if in_world:
            line = f"{st.get('player', '')}   x {st.get('x')}  y {st.get('y')}  z {st.get('z')}"
        lamp = "#4fe39a" if linked else "#ffc247" if suitlink.is_on() else "#5a6480"
        glow = 0.25 if linked or not suitlink.is_on() else 0.15 + 0.25 * abs((t % 1.6) / 0.8 - 1)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_a(lamp, glow))
        p.drawEllipse(QPointF(22, 24), 11, 11)
        p.setBrush(QColor(lamp))
        p.drawEllipse(QPointF(22, 24), 5, 5)
        self._words(p, QRectF(42, 8, w - 50, 32), title, 22, _a(pale, 1), True)
        p.setFont(px_font(13))
        p.setPen(_a(pale, 0.72))
        p.drawText(QRectF(14, 46, w - 28, 40), Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap, line)

        # the power ring
        power = float(st.get("power_percent", 0)) / 100
        self._power += (power - self._power) * 0.12
        cx, cy, r = 92.0, 176.0, 58.0
        ring = QRectF(cx - r, cy - r, r * 2, r * 2)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(_a(main, 0.16), 10))
        p.drawEllipse(ring)
        pen = QPen(QColor("#ff5a4e" if linked and power < 0.15 else main), 10)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        if self._power > 0.01:
            p.drawArc(ring, 90 * 16, int(-self._power * 360 * 16))
        p.setPen(QPen(_a(main, 0.45), 1.4))
        for k in range(3):                         # slow outer ticks
            p.drawArc(ring.adjusted(-11, -11, 11, 11), int((k * 120 + t * 14) * 16), 46 * 16)
        has = "power_percent" in st
        self._words(p, QRectF(cx - r, cy - 22, r * 2, 30), f"{st['power_percent']}%" if has else "—", 24, _a(pale, 1), True, True)
        self._words(p, QRectF(cx - r, cy + 8, r * 2, 18), "power", 12, _a(pale, 0.65), False, True)

        # bars
        x, y = 188.0, 112.0
        rows = [("Health", st.get("health"), st.get("max_health") or 20, "#ff6f7d"),
                ("Plating", st.get("plating_percent"), 100, main),
                ("Heat", st.get("heat_percent"), 100, "#ffb03a"),
                ("Missiles", st.get("missiles") if st.get("missiles_max") else None, st.get("missiles_max") or 1, pale)]
        for name, value, full, col in rows:
            self._words(p, QRectF(x, y, 74, 18), name, 13, _a(pale, 0.72))
            bar = QRectF(x + 74, y + 5, max(20.0, w - x - 128), 7)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_a(main, 0.13))
            p.drawRoundedRect(bar, 3.5, 3.5)
            if value is not None:
                p.setBrush(QColor(col))
                p.drawRoundedRect(QRectF(bar.x(), bar.y(), bar.width() * max(0.0, min(1.0, value / full)), 7), 3.5, 3.5)
            self._words(p, QRectF(bar.right() + 8, y, 46, 18), "—" if value is None else str(value), 13, _a(pale, 0.95), True)
            y += 32

        # what is going on
        auto = st.get("autopilot", "off")
        near = st.get("hostiles") or []
        facts = [("Weapon", st.get("weapon", "—")),
                 ("Flight", "—" if not st.get("suit") else auto if auto != "off" else "flying" if st.get("flying") else "on foot"),
                 ("Nearby", f"{len(near)}: {near[0]}" if near else "clear" if in_world else "—")]
        y = 258.0
        for name, value in facts:
            self._words(p, QRectF(14, y, 74, 20), name, 13, _a(pale, 0.6))
            p.setFont(px_font(13, QFont.Weight.DemiBold))
            p.setPen(_a(pale, 0.95))
            room = QRectF(92, y, w - 104, 20)
            p.drawText(room, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                       p.fontMetrics().elidedText(str(value), Qt.TextElideMode.ElideRight, int(room.width())))
            y += 23

    @staticmethod
    def _words(p, box, text, size, col, bold=False, middle=False):
        p.setFont(px_font(size, QFont.Weight.Bold if bold else QFont.Weight.Normal))
        p.setPen(col)
        p.drawText(box, (Qt.AlignmentFlag.AlignHCenter if middle else Qt.AlignmentFlag.AlignLeft)
                   | Qt.AlignmentFlag.AlignVCenter, str(text))


class _Picture(QLabel):
    """Drop a picture of a suit or a schematic here, or click to choose one."""
    chosen = pyqtSignal(str)
    EMPTY = "Drop a picture\nor schematic"
    KINDS = suitlink.PICTURES + suitlink.SCHEMATICS

    def __init__(self):
        super().__init__(self.EMPTY)
        self.setObjectName("drop")
        self.setAcceptDrops(True)
        self.setFixedSize(96, 76)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.path = ""

    def give(self, path: str) -> None:
        pix = QPixmap(path)
        self.path = path
        if pix.isNull():
            self.setText("Schematic\nready" if self.building() else "Picture\nready")
        else:
            self.setPixmap(pix.scaled(90, 70, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        self.chosen.emit(path)

    def building(self) -> bool:
        return self.path.lower().endswith(suitlink.SCHEMATICS)

    def clear_picture(self) -> None:
        self.path = ""
        self.setText(self.EMPTY)

    def mousePressEvent(self, _):
        kinds = " ".join("*" + k for k in self.KINDS)
        path, _f = QFileDialog.getOpenFileName(self, "A picture of the suit you want, or a schematic to build", "", f"Pictures and schematics ({kinds})")
        if path:
            self.give(path)

    @staticmethod
    def _first(e) -> str:
        return next((u.toLocalFile() for u in e.mimeData().urls() if u.toLocalFile().lower().endswith(_Picture.KINDS)), "")

    def dragEnterEvent(self, e):
        if self._first(e):
            e.acceptProposedAction()

    def dropEvent(self, e):
        path = self._first(e)
        if path:
            e.acceptProposedAction()
            self.give(path)


class SuitPanel(QWidget):
    toggled = pyqtSignal(bool)

    def __init__(self, who: str = "jarvis", parent=None):
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("Suit link")
        self.resize(440, 560)
        self.readout = _Readout()
        self.button = QPushButton()
        self.button.setObjectName("main")
        self.button.clicked.connect(lambda: self.toggled.emit(not suitlink.is_on()))
        self.folder = QPushButton("Choose mods folder")
        self.folder.clicked.connect(self._choose)
        self.speak = QCheckBox("Say suit warnings out loud")
        self.speak.setChecked(suitlink.speaks())
        self.speak.toggled.connect(suitlink.set_speaks)
        self.picture = _Picture()
        self.wish = QLineEdit()
        self.wish.setPlaceholderText("Changes? e.g. make it black, add wings")
        self.make = QPushButton("Make this suit")
        self.make.clicked.connect(self._make)
        self.wish.returnPressed.connect(self._make)
        self._busy = False
        for w in (self.button, self.folder, self.make):
            w.setCursor(Qt.CursorShape.PointingHandCursor)
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 14, 16, 16)
        box.addWidget(self.readout, 1)
        look = QHBoxLayout()
        look.setSpacing(10)
        side = QVBoxLayout()
        side.addWidget(self.wish)
        side.addWidget(self.make)
        look.addWidget(self.picture)
        look.addLayout(side, 1)
        box.addLayout(look)
        box.addWidget(self.speak)
        row = QHBoxLayout()
        row.addWidget(self.button, 1)
        row.addWidget(self.folder)
        box.addLayout(row)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self.show_for(who)

    def show_for(self, who: str) -> None:
        self.readout.who = who if who in reactors.PALETTES else "jarvis"
        main, pale, _other = reactors.PALETTES[self.readout.who]
        self.setStyleSheet(
            f"QWidget{{background:#070b14;color:{pale};font-size:13px;}}"
            "QPushButton{background:#111829;border:1px solid #27324c;border-radius:14px;padding:10px 16px;}"
            "QPushButton:hover{border-color:#6b7da8;}"
            f"QPushButton#main{{background:{main};color:#05070d;border:none;font-weight:700;}}"
            "QPushButton#main[linked=\"true\"]{background:#111829;border:1px solid #ff6f7d;color:#ff9aa3;}"
            f"QLabel#drop{{border:1px dashed {main};border-radius:12px;font-size:12px;}}"
            "QLineEdit{background:#111829;border:1px solid #27324c;border-radius:10px;padding:8px 10px;}"
            "QPushButton:disabled{color:#5a6480;}"
            f"QCheckBox::indicator{{width:16px;height:16px;border-radius:5px;border:1px solid {main};}}"
            f"QCheckBox::indicator:checked{{background:{main};}}" + TICK_CSS)
        self._tick()

    def showEvent(self, e):
        super().showEvent(e)
        self._timer.start(50)

    def hideEvent(self, e):
        super().hideEvent(e)
        self._timer.stop()                         # nothing runs while it is closed

    def _tick(self) -> None:
        on = suitlink.is_on()
        label = "Disconnect" if on else "Connect"
        if self.button.text() != label:
            self.button.setText(label)
            self.button.setProperty("linked", "true" if on else "false")
            self.button.style().unpolish(self.button)
            self.button.style().polish(self.button)
        self.folder.setVisible(on and not suitlink.linked())
        busy = self._busy or suitlink._working.locked()
        self.make.setEnabled(bool(self.picture.path) and not busy)
        words = "Making it…" if busy else "Build this" if self.picture.building() else "Make this suit"
        if self.make.text() != words:
            self.make.setText(words)
        self.readout.update()

    def _make(self) -> None:
        path, words, building = self.picture.path, self.wish.text().strip(), self.picture.building()
        if not path or self._busy or suitlink._working.locked():
            return
        self._busy = True
        self.picture.clear_picture()
        self.wish.clear()

        def work():
            try:
                if building:
                    said = suitlink.schematic(path)
                    suitlink._log(f"Suit: {said}")
                    suitlink._tell(said[:180])
                else:
                    suitlink.from_picture(path, words)
            finally:
                self._busy = False
        threading.Thread(target=work, daemon=True, name="suit-picture").start()

    def _choose(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "The mods folder with Skyforge in it")
        if folder:
            def work():
                suitlink.note = suitlink.install(folder)
            threading.Thread(target=work, daemon=True, name="suit-mod").start()
