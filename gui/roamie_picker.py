"""Roamie Studio: design, outfit, aura, tricks, focus timer and size for the companion."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon
from gui.style import TICK_CSS
from PyQt6.QtWidgets import (QCheckBox, QDialog, QGridLayout, QLabel, QPushButton, QScrollArea, QTabWidget,
                             QToolButton, QVBoxLayout, QWidget)

PICTURES = Path(__file__).resolve().parent.parent / "assets" / "roamie_designs"
DESIGNS = ("classic", "jarvis", "nova", "friday", "comet", "crystal", "lotus", "atom", "jelly", "ember", "frost",
           "bolt", "nebula", "cube", "moth", "gear", "planet", "prism", "pulse", "vortex", "lantern",
           "shuriken", "koi", "halo", "pixel", "owl", "cat", "zigzag", "robot", "ghost", "axolotl", "octopus", "sunflower",
           "mushroom", "ufo", "rocket", "dragonfly", "hourglass", "cloud", "cactus", "penguin", "glayos",
           "anime", "sarah", "adrian", "rita")
HATS = ("none", "crown", "wizard", "party", "headphones", "shades", "bow", "halo", "sprout",
        "catears", "bunny", "frog", "flowers", "strawberry", "nightcap", "chef")
AURAS = ("none", "sparkles", "hearts", "bubbles", "snow", "flames", "music", "moons", "rainbow", "hologram")
TRICKS = ("fireworks", "confetti", "meteors", "hearts", "portal", "lightning", "shockwave", "galaxy")
SIZES = (("default", "Normal"), ("small", "Small"), ("cursor", "Tiny pointer"))
TIMERS = ((5, "5 min break"), (15, "15 min"), (25, "25 min focus"), (50, "50 min deep work"), (0, "Stop timer"))
PER_ROW = 5


def title(key: str) -> str:
    return "EV" if key == "nova" else key.title()


class RoamiePicker(QDialog):
    def __init__(self, parent, current: str, follow: bool, on_pick, on_follow, extras: dict | None = None,
                 on_hat=None, on_aura=None, on_trick=None, on_timer=None, on_size=None, on_picture=None):
        super().__init__(parent)
        extras = extras or {}
        self.setWindowTitle("Roamie Studio")
        self.resize(630, 620)
        self.setStyleSheet(
            "QDialog,QScrollArea,QWidget#page{background:#0b0f17;} QLabel,QCheckBox{color:#e8eefc;} "
            "QTabWidget::pane{border:1px solid #26324a;border-radius:10px;} "
            "QTabBar::tab{background:#131a27;color:#9fb0d0;padding:8px 18px;border-radius:8px;margin:2px;} "
            "QTabBar::tab:selected{background:#24406e;color:#ffffff;} "
            "QToolButton,QPushButton{background:#131a27;color:#e8eefc;border:1px solid #26324a;border-radius:10px;"
            "padding:8px;} QToolButton:hover,QPushButton:hover{border-color:#5aa9ff;} "
            "QToolButton:checked,QPushButton:checked{border:2px solid #5aa9ff;background:#1a2740;} "
            "QScrollArea{border:none;} QScrollBar:vertical{background:transparent;width:8px;margin:2px 0;} "
            "QScrollBar::handle:vertical{background:#34476b;border-radius:4px;min-height:28px;} "
            "QScrollBar::handle:vertical:hover{background:#5aa9ff;} "
            "QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;} "
            "QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:transparent;} "
            "QCheckBox::indicator{width:15px;height:15px;border-radius:5px;border:1px solid #3a4f78;background:#131a27;} "
            "QCheckBox::indicator:checked{background:#5aa9ff;border-color:#5aa9ff;} " + TICK_CSS)
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 14, 16, 16)
        box.setSpacing(10)
        head = QLabel("Make your Roamie yours.")
        head.setStyleSheet("font-size:17px;font-weight:700;")
        box.addWidget(head)
        tabs = QTabWidget()
        box.addWidget(tabs)
        self.groups: dict[str, dict] = {}
        own = QPushButton("Use my own picture…  (PNG or JPG, stays on this PC)")
        own.clicked.connect(lambda _=False: on_picture and on_picture())
        box.addWidget(own)

        tabs.addTab(self._grid("design", DESIGNS, current, on_pick, pictures=True), "Designs")
        tabs.addTab(self._grid("hat", HATS, extras.get("hat") or "none", on_hat), "Outfits")
        tabs.addTab(self._grid("aura", AURAS, extras.get("aura") or "none", on_aura), "Auras")

        fun, layout = self._page()
        layout.addWidget(QLabel("Tricks: click one and watch your Roamie."), 0, 0, 1, 4)
        for i, name in enumerate(TRICKS):
            b = QPushButton(name.title())
            b.setMinimumHeight(48)
            b.clicked.connect(lambda _=False, n=name: on_trick and on_trick(n))
            layout.addWidget(b, 1 + i // 4, i % 4)
        layout.addWidget(QLabel("Focus timer: Roamie wears it as a ring and celebrates when it ends."), 4, 0, 1, 4)
        for i, (minutes, text) in enumerate(TIMERS):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, m=minutes: on_timer and on_timer(m))
            layout.addWidget(b, 5 + i // 4, i % 4)
        layout.setRowStretch(8, 1)
        tabs.addTab(fun, "Tricks and timer")

        settings, layout = self._page()
        self.follow = QCheckBox("Follow my mouse (off: it waits in the corner)")
        self.follow.setChecked(follow)
        self.follow.toggled.connect(on_follow)
        layout.addWidget(self.follow, 0, 0, 1, 3)
        layout.addWidget(QLabel("Size"), 1, 0, 1, 3)
        sizes = self.groups.setdefault("size", {})
        for i, (key, text) in enumerate(SIZES):
            b = QPushButton(text)
            b.setCheckable(True)
            b.setChecked(key == (extras.get("size") or "default"))
            b.clicked.connect(lambda _=False, k=key: self._pick("size", k, on_size))
            sizes[key] = b
            layout.addWidget(b, 2, i)
        layout.setRowStretch(3, 1)
        tabs.addTab(settings, "Settings")

    def _page(self):
        page = QWidget()
        page.setObjectName("page")
        return page, QGridLayout(page)

    def _grid(self, group: str, keys, current: str, callback, pictures: bool = False):
        area = QScrollArea()
        area.setWidgetResizable(True)
        page, grid = self._page()
        buttons = self.groups.setdefault(group, {})
        for i, name in enumerate(keys):
            b = QToolButton()
            b.setText(title(name))
            b.setCheckable(True)
            b.setChecked(name == current)
            pic = PICTURES / f"{name}.png"
            if pictures and pic.is_file():
                b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
                b.setIcon(QIcon(str(pic)))
                b.setIconSize(QSize(84, 84))
                b.setFixedSize(106, 118)
            else:
                b.setFixedSize(106, 56)
            b.clicked.connect(lambda _=False, n=name: self._pick(group, n, callback))
            grid.addWidget(b, i // PER_ROW, i % PER_ROW)
            buttons[name] = b
        grid.setRowStretch(len(keys) // PER_ROW + 1, 1)
        area.setWidget(page)
        return area

    def _pick(self, group: str, name: str, callback) -> None:
        for key, b in self.groups[group].items():
            b.setChecked(key == name)
        if callback:
            callback(name)
