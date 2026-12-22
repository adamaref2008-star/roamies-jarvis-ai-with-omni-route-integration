"""The four Roamies in a row, taking turns to talk."""
from __future__ import annotations

import threading
from pathlib import Path

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QGuiApplication
from PyQt6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from core import custom_picture, debate, debate_voice
from gui.mini_chat import Orb

PICTURES = Path(__file__).resolve().parent.parent / "assets" / "roamie_designs"
DEFAULT_LOOKS = {"jarvis": "jarvis", "ultron": "ultren", "friday": "friday", "nova": "zigzag"}


def face_of(who: str):
    from memory.config_manager import get_plugin_config
    look = get_plugin_config("roamies").get(f"style_{who}") or DEFAULT_LOOKS[who]
    return custom_picture.path_for(who) if look == "custom" else PICTURES / f"{look}.png"


class DebateView(QWidget):
    turned_off = pyqtSignal()
    speech_over = pyqtSignal(int)                 # a spoken line finished (its ticket)
    mic = pyqtSignal(bool)                        # True: close the microphone while they talk

    def __init__(self):
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setFixedWidth(520)
        self.setStyleSheet(
            "QWidget#card{background:#0a0e17;border:1px solid #2a3855;border-radius:22px;} "
            "QLabel{color:#e9eefb;} QLabel#q{color:#8b98b8;font-size:12px;} "
            "QPushButton{background:#141b2a;color:#c3cee8;border:1px solid #232e47;border-radius:12px;padding:5px 12px;}")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        card = QWidget()
        card.setObjectName("card")
        outer.addWidget(card)
        box = QVBoxLayout(card)
        box.setContentsMargins(16, 14, 16, 14)
        self.question = QLabel()
        self.question.setObjectName("q")
        self.question.setWordWrap(True)
        self.question.setTextFormat(Qt.TextFormat.PlainText)
        box.addWidget(self.question)
        row = QHBoxLayout()
        self.orbs: dict[str, Orb] = {}
        self.names: dict[str, QLabel] = {}
        for key, (name, colour, _m) in debate.CAST.items():
            col = QVBoxLayout()
            orb = Orb(84)
            orb.color = QColor(colour)
            label = QLabel(name)
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            col.addWidget(orb, 0, Qt.AlignmentFlag.AlignHCenter)
            col.addWidget(label)
            row.addLayout(col)
            self.orbs[key], self.names[key] = orb, label
        box.addLayout(row)
        self.line = QLabel()
        self.line.setWordWrap(True)
        self.line.setTextFormat(Qt.TextFormat.PlainText)
        self.line.setMinimumHeight(86)
        box.addWidget(self.line)
        buttons = QHBoxLayout()
        self.voice_btn = QPushButton()
        self.voice_btn.clicked.connect(lambda _=False: self._toggle_voice())
        buttons.addWidget(self.voice_btn)
        buttons.addStretch()
        self._ticket = 0
        self.speech_over.connect(self._spoken)
        off = QPushButton("Turn arguing off")
        off.clicked.connect(lambda _=False: (self.turned_off.emit(), self.close_view()))
        close = QPushButton("Close")
        close.clicked.connect(lambda _=False: self.close_view())
        buttons.addWidget(off)
        buttons.addWidget(close)
        box.addLayout(buttons)
        self._steps: list = []
        self._next = QTimer(self)
        self._next.setSingleShot(True)
        self._next.timeout.connect(self._step)
        self._spin = QTimer(self)
        self._spin.timeout.connect(lambda: [o.update() for o in self.orbs.values()])

    def play(self, result: dict) -> None:
        for key, orb in self.orbs.items():
            orb.set_face(face_of(key))
        self.question.setText(result["question"])
        turns = result["turns"] or [{"who": k, "say": v} for k, v in result["answers"].items()]
        self._silence()
        self._voice_label()
        self._steps = [(t["who"], t["say"]) for t in turns]
        if result["verdict"]:
            self._steps.append((None, "Verdict: " + result["verdict"]))
        self.adjustSize()
        area = QGuiApplication.primaryScreen().availableGeometry()
        self.move(area.center().x() - self.width() // 2, area.bottom() - self.sizeHint().height() - 40)
        self.show()
        self.raise_()
        self._spin.start(50)
        self._step()

    def _voice_label(self) -> None:
        self.voice_btn.setText("🔊 Voices on" if debate.speaking() else "🔇 Voices off")

    def _toggle_voice(self) -> None:
        debate.set_speaking(not debate.speaking())
        self._voice_label()
        if not debate.speaking():
            self._silence()
            if self._steps:
                self._next.start(2500)

    def _silence(self) -> None:
        """Cut off whatever is being said and give the microphone back."""
        self._ticket += 1
        debate_voice.stop()
        self.mic.emit(False)

    def _say(self, who, text: str) -> None:
        self._ticket += 1
        ticket = self._ticket
        self.mic.emit(True)                       # or the assistant would answer the argument

        def work():
            try:
                debate_voice.speak(who, text, lambda: ticket == self._ticket)
            except Exception as e:
                print(f"[Debate] voice: {e}")
                threading.Event().wait(1.6 + 0.06 * len(text))      # read it instead
            self.speech_over.emit(ticket)
        threading.Thread(target=work, daemon=True, name="debate-voice").start()

    def _spoken(self, ticket: int) -> None:
        if ticket != self._ticket:
            return
        if self._steps:
            self._next.start(250)
        else:
            self.mic.emit(False)

    def _step(self) -> None:
        if not self._steps:
            self._next.stop()
            return
        who, text = self._steps.pop(0)
        for key, orb in self.orbs.items():
            talking = key == who
            orb.busy = orb.hover = talking
            colour = debate.CAST[key][1]
            self.names[key].setStyleSheet(f"color:{colour};font-weight:700;" if talking or who is None
                                          else "color:#5d6885;")
        colour = debate.CAST[who][1] if who else "#e9eefb"
        name = debate.CAST[who][0] + ": " if who else ""
        self.line.setStyleSheet(f"background:#121a2a;border:1px solid {colour};border-radius:14px;padding:10px 14px;")
        self.line.setText(name + text)
        self.adjustSize()
        if debate.speaking():
            self._say(who, text)                  # the next line starts when this one ends
        elif self._steps:
            self._next.start(int(1600 + 60 * len(text)))

    def close_view(self) -> None:
        self._steps = []
        self._silence()
        self._next.stop()
        self._spin.stop()
        self.hide()
