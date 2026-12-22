"""The ROAMIE button's window: every companion design, click one to wear it."""
from __future__ import annotations

from pathlib import Path

from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QCheckBox, QDialog, QGridLayout, QLabel, QScrollArea, QToolButton, QVBoxLayout, QWidget

PICTURES = Path(__file__).resolve().parent.parent / "assets" / "roamie_designs"
DESIGNS = ("classic", "jarvis", "nova", "friday", "comet", "crystal", "lotus", "atom", "jelly", "ember", "frost",
           "bolt", "nebula", "cube", "moth", "gear", "planet", "prism", "pulse", "vortex", "lantern",
           "shuriken", "koi", "halo", "pixel", "owl", "cat", "robot", "ghost", "axolotl", "octopus", "sunflower", "mushroom", "ufo", "rocket", "dragonfly", "hourglass", "cloud", "cactus", "penguin", "glayos", "anime", "sarah", "adrian", "rita")
PER_ROW = 5


class RoamiePicker(QDialog):
    def __init__(self, parent, current: str, follow: bool, on_pick, on_follow):
        super().__init__(parent)
        self.setWindowTitle("Roamie designs")
        self.resize(620, 580)
        self.setStyleSheet("QDialog,QScrollArea,QWidget#grid{background:#0b0f17;} QLabel,QCheckBox{color:#e8eefc;} "
                           "QToolButton{background:#131a27;color:#e8eefc;border:1px solid #26324a;border-radius:10px;"
                           "padding:6px;} QToolButton:hover{border-color:#5aa9ff;} "
                           "QToolButton:checked{border:2px solid #5aa9ff;background:#1a2740;}")
        box = QVBoxLayout(self)
        box.addWidget(QLabel("Pick a design for the assistant you're talking to now."))
        self.follow = QCheckBox("Follow my mouse (off: it waits in the corner)")
        self.follow.setChecked(follow)
        self.follow.toggled.connect(on_follow)
        box.addWidget(self.follow)
        area = QScrollArea()
        area.setWidgetResizable(True)
        inner = QWidget()
        inner.setObjectName("grid")
        grid = QGridLayout(inner)
        self.buttons: dict[str, QToolButton] = {}
        for i, name in enumerate(DESIGNS):
            b = QToolButton()
            b.setText("EV" if name == "nova" else name.title())
            b.setCheckable(True)
            b.setChecked(name == current)
            b.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
            pic = PICTURES / f"{name}.png"
            if pic.is_file():
                b.setIcon(QIcon(str(pic)))
                b.setIconSize(QSize(84, 84))
            b.setFixedSize(106, 118)
            b.clicked.connect(lambda _=False, n=name: self._pick(n, on_pick))
            grid.addWidget(b, i // PER_ROW, i % PER_ROW)
            self.buttons[name] = b
        area.setWidget(inner)
        box.addWidget(area)

    def _pick(self, name: str, on_pick) -> None:
        for key, b in self.buttons.items():
            b.setChecked(key == name)
        on_pick(name)
