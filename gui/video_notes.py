"""The video study window: paste a link, read the key points, see the map, ask questions."""
from __future__ import annotations

import html
import threading

from PyQt6.QtCore import Qt, QUrl, pyqtSignal
from PyQt6.QtGui import QDesktopServices
from PyQt6.QtWidgets import (QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QTabWidget,
                             QTextBrowser, QVBoxLayout, QWidget)

from core import videostudy
from gui.notes_panel import Diagram


class VideoPanel(QWidget):
    done = pyqtSignal(object)

    def __init__(self, ask=videostudy.watch, say=None):
        super().__init__(None, Qt.WindowType.Window)
        self.setWindowTitle("Video notes")
        self.resize(820, 680)
        self.setStyleSheet(
            "QWidget{background:#0b101c;color:#e9eefb;font-size:14px;} "
            "QPushButton{background:#17213a;border:1px solid #2d3c60;border-radius:10px;padding:8px 14px;} "
            "QLineEdit{background:#121a2b;border:1px solid #2d3c60;border-radius:10px;padding:8px;} "
            "QTextBrowser{border:none;} a{color:#8fe3ff;}")
        self.ask, self.say = ask, say
        self.notes: dict | None = None
        self.busy = False
        self.done.connect(lambda finish: finish())
        box = QVBoxLayout(self)
        top = QHBoxLayout()
        self.link = QLineEdit()
        self.link.setPlaceholderText("Paste a YouTube link and press Enter")
        self.link.returnPressed.connect(lambda: self.start(self.link.text()))
        go = QPushButton("Summarise")
        go.clicked.connect(lambda _=False: self.start(self.link.text()))
        top.addWidget(self.link, 1)
        top.addWidget(go)
        box.addLayout(top)
        self.status = QLabel("The video has to be public.")
        self.status.setTextFormat(Qt.TextFormat.PlainText)
        self.status.setWordWrap(True)
        box.addWidget(self.status)
        self.tabs = QTabWidget()
        self.text = QTextBrowser()
        self.text.setOpenLinks(False)
        self.text.anchorClicked.connect(self._open)
        self.diagram = Diagram()
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(self.diagram)
        self.answers = QTextBrowser()
        self.tabs.addTab(self.text, "Key points")
        self.tabs.addTab(area, "Mind map")
        self.tabs.addTab(self.answers, "Questions")
        box.addWidget(self.tabs, 1)
        self.question = QLineEdit()
        self.question.setPlaceholderText("Ask about this video and press Enter")
        self.question.returnPressed.connect(self._typed)
        box.addWidget(self.question)
        row = QHBoxLayout()
        for label, slot in (("Keep the flashcards", self.keep), ("Save notes", self.save)):
            button = QPushButton(label)
            button.clicked.connect(lambda _=False, s=slot: s())
            row.addWidget(button)
        box.addLayout(row)

    def _open(self, url: QUrl) -> None:
        if videostudy.video_url(url.toString()):          # only ever this video's own site
            QDesktopServices.openUrl(url)

    def _run(self, work, finish) -> None:
        self.busy = True

        def go():
            try:
                result, error = work(), ""
            except Exception as e:
                result, error = None, str(e)[:200]

            def back():
                self.busy = False
                finish(result, error)
            self.done.emit(back)
        threading.Thread(target=go, daemon=True, name="video-notes").start()

    def start(self, link: str) -> None:
        url = videostudy.video_url(link)
        if not url:
            self.status.setText("That isn't a YouTube video link.")
            return
        if self.busy:
            self.status.setText("Still working on the last one. Give it a moment.")
            return
        self.link.setText(url)
        self.status.setText("Watching the video… carry on, I'll fill this in when it's ready. "
                            "Long videos take a few minutes.")

        def finish(notes, error):
            if not notes:
                self.status.setText("I couldn't summarise it: " + error)
            else:
                self.notes = notes
                self.text.setHtml(videostudy.as_html(notes))
                self.diagram.show_map(videostudy.mind_map(notes))
                self.answers.clear()
                self.tabs.setCurrentIndex(0)
                self.status.setText(f"Ready: {len(notes['sections'])} parts, {len(notes['cards'])} flashcards.")
                self.show()
            if self.say:
                self.say(f"Tell the user in one sentence that the notes on '{notes['title']}' are ready."
                         if notes else "Tell the user in one sentence the video could not be summarised: " + error)
        self._run(lambda: videostudy.summarise(url, self.ask), finish)

    def _typed(self) -> None:
        text = self.question.text().strip()
        if text:
            self.question.clear()
            self.question_about(text)

    def question_about(self, text: str) -> None:
        if not self.notes:
            self.status.setText("Summarise a video first.")
            return
        if self.busy:
            self.status.setText("One moment, I'm still on the last thing.")
            return
        url = self.notes["url"]
        self.status.setText("Looking at the video again…")
        self.tabs.setCurrentIndex(2)

        def finish(answer, error):
            answer = answer or "I couldn't answer that: " + error
            body = html.escape(answer).replace("\n", "<br>")
            self.answers.append(f"<p><b>{html.escape(text)}</b><br>{body}</p>")
            self.status.setText("Ready.")
            if self.say:
                self.say("Answer the user briefly from this, which is on their screen: " + answer[:900])
        self._run(lambda: self.ask(url, text), finish)

    def keep(self) -> None:
        if not self.notes:
            self.status.setText("Summarise a video first.")
            return
        n = videostudy.keep_cards(self.notes)
        self.status.setText(f"{n} flashcards saved. Say 'quiz me on {self.notes['title']}'.")

    def save(self) -> None:
        if not self.notes:
            self.status.setText("Summarise a video first.")
            return
        self.status.setText(f"Saved to {videostudy.save(self.notes)}")
