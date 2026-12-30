"""The learning window: pick a language, study a lesson, hear the words, practise."""
from __future__ import annotations

import threading

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
                             QVBoxLayout, QWidget)

from gui.style import ARROW_CSS
from core import debate_voice, tutor
from core.study import recall

SUGGESTED = ("Spanish", "French", "Arabic", "German", "Japanese", "Korean", "Chinese", "Italian",
             "Portuguese", "Russian", "Turkish", "Hindi")


def _label(text: str = "", style: str = "") -> QLabel:
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setWordWrap(True)
    label.setStyleSheet(style)
    return label


class TutorPanel(QWidget):
    done = pyqtSignal(object)                      # work finished on another thread
    converse = pyqtSignal(str)                     # "start talking practice"

    def __init__(self):
        super().__init__(None, Qt.WindowType.Window)
        self.setWindowTitle("Learn a language")
        self.resize(520, 700)
        self.setStyleSheet(
            "QWidget{background:#0b101c;color:#e9eefb;font-size:14px;} "
            "QPushButton{background:#17213a;border:1px solid #2d3c60;border-radius:10px;padding:8px 14px;} "
            "QPushButton:hover{border-color:#8fe3ff;} QPushButton:disabled{color:#5d6885;} "
            "QComboBox,QLineEdit{background:#121a2b;border:1px solid #2d3c60;border-radius:10px;padding:8px;} "
            "QLineEdit:focus,QComboBox:focus{border-color:#8fe3ff;} QComboBox::drop-down{border:none;width:26px;} "
            "QScrollBar:vertical{background:transparent;width:8px;} QScrollBar::handle:vertical{background:#2d3c60;border-radius:4px;min-height:28px;} "
            "QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;} "
            "QScrollBar::add-page:vertical,QScrollBar::sub-page:vertical{background:transparent;} " + ARROW_CSS)
        self._busy = False
        self.card: dict | None = None
        self.done.connect(lambda finish: finish())
        box = QVBoxLayout(self)
        box.setContentsMargins(16, 16, 16, 16)
        box.setSpacing(12)
        top = QHBoxLayout()
        self.language = QComboBox()
        self.language.setEditable(True)            # any language: type it
        started = list(tutor.state()["languages"])
        self.language.addItems(started + [n for n in SUGGESTED if n not in started])
        self.language.setCurrentText(tutor.state().get("current") or "Spanish")
        self.level = QComboBox()
        self.level.addItems(tutor.LEVELS)
        self.new_btn = QPushButton("New lesson")
        self.new_btn.clicked.connect(lambda _=False: self.new_lesson())
        top.addWidget(self.language, 1)
        top.addWidget(self.level)
        top.addWidget(self.new_btn)
        box.addLayout(top)
        self.status = _label("", "color:#8b98b8;")
        box.addWidget(self.status)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setStyleSheet("QScrollArea{border:none;}")
        holder = QWidget()
        self.words = QVBoxLayout(holder)
        self.words.setAlignment(Qt.AlignmentFlag.AlignTop)
        area.setWidget(holder)
        box.addWidget(area, 1)

        self.question = _label("", "font-size:17px;font-weight:700;color:#ffe27a;")
        self.answer = QLineEdit()
        self.answer.setPlaceholderText("Type your answer, then press Enter")
        self.answer.returnPressed.connect(self.check)
        self.feedback = _label()
        for w in (self.question, self.answer, self.feedback):
            box.addWidget(w)
        bottom = QHBoxLayout()
        practise = QPushButton("Practise words")
        practise.clicked.connect(lambda _=False: self.ask_next())
        talk = QPushButton("Talk with me")
        talk.clicked.connect(lambda _=False: self.converse.emit(
            tutor.conversation_request(tutor.tidy(self.language.currentText()))))
        bottom.addWidget(practise)
        bottom.addWidget(talk)
        box.addLayout(bottom)
        self.show_lesson()

    def _run(self, work, finish) -> None:
        def go():
            try:
                result = work()
            except Exception as e:
                result = {"error": str(e)[:160]}
            self.done.emit(lambda: finish(result))
        threading.Thread(target=go, daemon=True, name="tutor").start()

    # ── lessons ──
    def new_lesson(self) -> None:
        if self._busy:
            return
        self._busy = True
        self.new_btn.setEnabled(False)
        self.status.setText("Writing your lesson…")
        language, level = self.language.currentText(), self.level.currentText()

        def finish(made):
            self._busy = False
            self.new_btn.setEnabled(True)
            if made.get("error"):
                self.status.setText(made["error"])
            else:
                self.show_lesson()
        self._run(lambda: tutor.lesson(language, level), finish)

    def show_lesson(self) -> None:
        while self.words.count():
            item = self.words.takeAt(0).widget()
            if item is not None:
                item.deleteLater()
        data = tutor.state()
        current = data.get("current")
        mine = data["languages"].get(current)
        if not mine or not mine.get("last"):
            self.status.setText("Choose a language (or type any other) and press New lesson.")
            return
        self.language.setCurrentText(current)
        self.level.setCurrentText(mine["level"])
        last = mine["last"]
        self.status.setText(f"{current}, lesson {mine['lessons']}: {last['title']}")
        for w in last["words"]:
            row = QWidget()
            line = QHBoxLayout(row)
            line.setContentsMargins(0, 2, 0, 2)
            text = _label(f"{w['word']}\n{w['say']}  —  {w['meaning']}")
            hear = QPushButton("🔊")
            hear.setFixedWidth(52)
            hear.clicked.connect(lambda _=False, word=w["word"]: self.hear(word))
            line.addWidget(text, 1)
            line.addWidget(hear)
            self.words.addWidget(row)
        self.words.addWidget(_label("💡 " + last["tip"], "color:#8fe3ff;padding-top:8px;"))

    def hear(self, word: str) -> None:
        def finish(result):
            if isinstance(result, dict):
                self.status.setText("Couldn't play that word: " + result["error"])
        self._run(lambda: debate_voice.speak("jarvis", word), finish)

    # ── practice ──
    def ask_next(self) -> None:
        self.card = tutor.next_card(self.language.currentText())
        self.feedback.setText("")
        self.answer.clear()
        self.question.setText(self.card["q"] if self.card else "No words yet: press New lesson first.")
        self.answer.setFocus()

    def check(self) -> None:
        card, said = self.card, self.answer.text()
        if not card:
            return
        self.card = None
        self.feedback.setText("Checking…")

        def finish(result):
            if result.get("error"):
                self.card = card
                self.feedback.setText(result["error"])
                return
            mark = {"right": "✅", "partial": "🟡", "wrong": "❌"}[result["verdict"]]
            self.feedback.setText(f"{mark} {result['feedback']}\nAnswer: {result['answer']}   "
                                  "(press Practise words for the next one)")
        self._run(lambda: recall.answer(card["id"], said), finish)
