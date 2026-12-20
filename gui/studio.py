"""gui/studio.py — the Studio: JARVIS's coding work, shown beside the HUD.

When the assistant writes code or builds a website, this panel opens at the side
and shows it happening: one tab per file, the code typed in with colour, a live
preview of the page once it is written, and what running it printed.

It draws snapshots published by core/studio.py. Everything here runs on the Qt
main thread; other threads reach it through `JarvisUI.show_studio`.

The preview uses Qt WebEngine when it is installed (`pip install
PyQt6-WebEngine`) and a plain Qt text browser otherwise. The text browser draws
simple pages only, so the panel says so and offers "open in browser".
"""
from __future__ import annotations

import re
import time
from collections import deque
from pathlib import Path

# WebEngine has to be imported before the QApplication exists, and this module is
# imported with the window, so it is. Nothing is *started* here: the web view is
# only created the first time a page is previewed, so JARVIS opens exactly as
# fast as it did without it.
try:
    from PyQt6.QtWebEngineWidgets import QWebEngineView
    from PyQt6.QtWebEngineCore import QWebEngineSettings
    HAVE_WEB = True
except Exception:                      # noqa: BLE001 - optional, never fatal
    QWebEngineView = QWebEngineSettings = None
    HAVE_WEB = False

from PyQt6.QtCore import Qt, QTimer, QUrl, pyqtSignal
from PyQt6.QtGui import (
    QColor, QDesktopServices, QFont, QSyntaxHighlighter, QTextCharFormat,
    QTextCursor,
)
from PyQt6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QPlainTextEdit, QPushButton,
    QSizePolicy, QStackedWidget, QTabBar, QTextBrowser, QVBoxLayout, QWidget,
)

from gui.style import btn_css, mono_font, px_font, scroll_css
from gui.theme import C
from gui.widgets import HoloPanel, IconButton


# ── syntax colour ─────────────────────────────────────────────────────────────
_KEYWORDS = (
    "def class return if elif else for while in not and or is None True False "
    "import from as with try except finally raise yield lambda pass break continue "
    "global nonlocal async await self "
    "function const let var new this typeof instanceof null undefined true false "
    "export default extends super static switch case do throw catch of void "
    "public private protected interface enum struct impl fn pub use mod match "
    "int float double bool string char long short unsigned package namespace "
    "func type range defer go select chan"
).split()
_KW = re.compile(r"\b(?:" + "|".join(_KEYWORDS) + r")\b")
_NUM = re.compile(r"\b\d+(?:\.\d+)?\b")
_STR = re.compile(r"\"(?:[^\"\\\n]|\\.)*\"?|'(?:[^'\\\n]|\\.)*'?|`(?:[^`\\]|\\.)*`?")
_TAG = re.compile(r"</?[A-Za-z][\w:-]*|/?>")
_ATTR = re.compile(r"\b[\w:-]+(?==)")
_CSS_PROP = re.compile(r"[\w-]+(?=\s*:)")
_HASH_COMMENT = {"python", "bash", "ruby", "yaml", "toml", "powershell", "text"}


def _fmt(colour: str, bold: bool = False, italic: bool = False) -> QTextCharFormat:
    f = QTextCharFormat()
    f.setForeground(QColor(colour))
    if bold:
        f.setFontWeight(QFont.Weight.Bold)
    f.setFontItalic(italic)
    return f


class CodeHighlighter(QSyntaxHighlighter):
    """A small, language-agnostic highlighter. It is not a parser: it colours
    comments, strings, numbers, keywords and (for web files) tags and
    properties, which is what makes code readable while it is being typed.
    Multi-line `/* */` and `<!-- -->` comments are carried between lines."""

    def __init__(self, doc):
        super().__init__(doc)
        self.lang = "text"
        self._recolour()

    def _recolour(self) -> None:
        self._f_kw = _fmt(C.PRI, bold=True)
        self._f_str = _fmt(C.AMB)
        self._f_num = _fmt(C.GREEN)
        self._f_com = _fmt(C.TEXT_DIM, italic=True)
        self._f_tag = _fmt(C.ACC2)
        self._f_attr = _fmt(C.TEXT_MED)

    def set_language(self, lang: str) -> None:
        self.lang = (lang or "text").lower()
        self._recolour()
        self.rehighlight()

    def _block_comments(self, text: str, open_: str, close: str, state: int) -> list:
        """Spans [start, end) inside block comments, and the state after the line."""
        spans, i = [], 0
        inside = state == 1
        start = 0
        while i <= len(text):
            if inside:
                j = text.find(close, i)
                if j < 0:
                    spans.append((start, len(text)))
                    return spans, 1
                spans.append((start, j + len(close)))
                i, inside = j + len(close), False
            else:
                j = text.find(open_, i)
                if j < 0:
                    break
                start, i, inside = j, j + len(open_), True
        return spans, 0

    def highlightBlock(self, text: str) -> None:
        lang = self.lang
        web = lang in ("html", "xml")
        blocks = ("<!--", "-->") if web else (
            ("/*", "*/") if lang not in _HASH_COMMENT else None)
        spans, state = [], 0
        if blocks:
            spans, state = self._block_comments(text, blocks[0], blocks[1],
                                                self.previousBlockState())
        self.setCurrentBlockState(state)

        def covered(a: int, b: int) -> bool:
            return any(s <= a and b <= e for s, e in spans)

        if web:
            for m in _TAG.finditer(text):
                self.setFormat(m.start(), m.end() - m.start(), self._f_tag)
            for m in _ATTR.finditer(text):
                self.setFormat(m.start(), m.end() - m.start(), self._f_attr)
        elif lang == "css":
            for m in _CSS_PROP.finditer(text):
                self.setFormat(m.start(), m.end() - m.start(), self._f_attr)
        else:
            for m in _KW.finditer(text):
                self.setFormat(m.start(), m.end() - m.start(), self._f_kw)
        for m in _NUM.finditer(text):
            self.setFormat(m.start(), m.end() - m.start(), self._f_num)
        for m in _STR.finditer(text):
            self.setFormat(m.start(), m.end() - m.start(), self._f_str)

        # line comments last, so they paint over strings and keywords
        marker = ("#" if lang in _HASH_COMMENT else
                  "--" if lang == "sql" else None if web else "//")
        if marker and lang != "css":
            quote = None
            for i, ch in enumerate(text):
                if quote:
                    if ch == quote and text[i - 1] != "\\":
                        quote = None
                elif ch in "\"'`":
                    quote = ch
                elif text.startswith(marker, i):
                    if marker == "#" and lang == "text":
                        break
                    self.setFormat(i, len(text) - i, self._f_com)
                    break
        for a, b in spans:
            self.setFormat(a, b - a, self._f_com)


# ── the panel ─────────────────────────────────────────────────────────────────
_MARKS = {"waiting": "○", "writing": "✎", "fixing": "↻", "done": "✓", "failed": "✕"}
_WEB_EXT = (".html", ".htm")


def _tail(text: str, n: int) -> str:
    return text if len(text) <= n else "…" + text[-n:]


class StudioPanel(HoloPanel):
    """The side panel. `show_snapshot()` is its only way in."""

    closed = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__("STUDIO", "", parent=parent)
        self.setObjectName("StudioPanel")
        self.setMinimumWidth(320)

        self._sid = None                 # session shown
        self._files: dict[str, dict] = {}
        self._order: list[str] = []
        self._shown_rev: dict[str, int] = {}
        self._queue: deque[str] = deque()
        self._typing: str | None = None
        self._text = ""
        self._pos = 0
        self._typing_rev = 0
        self._programmatic = False
        self._finished = False
        self._auto_previewed = False
        self._preview = None             # created on first use
        self._preview_is_web = False
        self._folder = ""

        close = IconButton("close", 22)
        close.setToolTip("Close the Studio  [F6 opens it again]")
        close.clicked.connect(self._close)
        self.add_header_widget(close)

        # status line
        self._status = QLabel("")
        self._status.setFont(px_font(11, mono=True))
        self._status.setStyleSheet(f"color:{C.TEXT_MED}; background:transparent;")
        self._status.setWordWrap(False)
        self.body.addWidget(self._status)

        # one tab per file
        self._tabs = QTabBar()
        self._tabs.setExpanding(False)
        self._tabs.setUsesScrollButtons(True)
        self._tabs.setElideMode(Qt.TextElideMode.ElideMiddle)
        self._tabs.setDrawBase(False)
        self._tabs.setFont(px_font(11, mono=True))
        self._tabs.currentChanged.connect(self._on_tab)
        self.body.addWidget(self._tabs)

        # CODE | PREVIEW | LOG, and the buttons that act on the work
        bar = QHBoxLayout()
        bar.setSpacing(4)
        self._view_btns: dict[str, QPushButton] = {}
        for key, text in (("code", "CODE"), ("preview", "PREVIEW"), ("log", "LOG")):
            b = QPushButton(text)
            b.setCheckable(True)
            b.setFixedHeight(24)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            b.clicked.connect(lambda _c=False, k=key: self._set_view(k))
            self._view_btns[key] = b
            bar.addWidget(b)
        bar.addStretch(1)
        self._copy_btn = self._small("COPY", "Copy this file", self._copy)
        self._web_btn = self._small("BROWSER", "Open the page in your browser", self._open_page)
        self._dir_btn = self._small("FOLDER", "Open the folder", self._open_folder)
        for b in (self._copy_btn, self._web_btn, self._dir_btn):
            bar.addWidget(b)
        self.body.addLayout(bar)

        # views
        self._stack = QStackedWidget()
        self._editor = QPlainTextEdit()
        self._editor.setReadOnly(True)
        self._editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self._editor.setFont(mono_font(10))
        self._editor.setTabStopDistance(self._editor.fontMetrics().horizontalAdvance(" ") * 4)
        self._editor.setPlaceholderText("Waiting for the code…")
        self._light = CodeHighlighter(self._editor.document())
        self._log = QPlainTextEdit()
        self._log.setReadOnly(True)
        self._log.setFont(mono_font(10))
        self._placeholder = QLabel("")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setWordWrap(True)
        self._stack.addWidget(self._editor)           # 0
        self._stack.addWidget(self._placeholder)    # 1  (replaced by the preview)
        self._stack.addWidget(self._log)            # 2
        self._stack.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.body.addWidget(self._stack, stretch=1)

        self._note = QLabel("")
        self._note.setWordWrap(True)
        self._note.setFont(px_font(10))
        self.body.addWidget(self._note)

        self._timer = QTimer(self)
        self._timer.setInterval(24)
        self._timer.timeout.connect(self._tick)

        self._view = "code"
        self._restyle()
        self._set_view("code")
        self._sync_buttons()

    # ── look ────────────────────────────────────────────────────────────────
    def _small(self, text: str, tip: str, fn) -> QPushButton:
        b = QPushButton(text)
        b.setFixedHeight(24)
        b.setToolTip(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        b.setStyleSheet(btn_css("dim", "center"))
        b.setFont(px_font(10, mono=True))
        b.clicked.connect(lambda _c=False: fn())
        return b

    def _restyle(self) -> None:
        edit = f"""
            QPlainTextEdit {{ background: {C.BG}; color: {C.WHITE};
                border: 1px solid {C.BORDER}; selection-background-color: {C.PRI_DIM};
                padding: 4px; }}
        """ + scroll_css() + f"""
            QScrollBar:horizontal {{ background: transparent; height: 6px; border: none; }}
            QScrollBar::handle:horizontal {{ background: {C.BORDER_B}; min-width: 20px; }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
        """
        self._editor.setStyleSheet(edit)
        self._log.setStyleSheet(edit)
        self._placeholder.setStyleSheet(
            f"color:{C.TEXT_DIM}; background:{C.BG}; border:1px solid {C.BORDER}; padding:14px;")
        self._note.setStyleSheet(f"color:{C.TEXT_DIM}; background:transparent;")
        self._tabs.setStyleSheet(f"""
            QTabBar::tab {{ background: {C.PANEL}; color: {C.TEXT_DIM};
                border: 1px solid {C.BORDER}; border-bottom: none; padding: 3px 9px;
                margin-right: 2px; }}
            QTabBar::tab:selected {{ background: {C.PRI_GHO}; color: {C.WHITE};
                border-color: {C.PRI_DIM}; border-top: 2px solid {C.PRI}; }}
            QTabBar::tab:hover {{ color: {C.PRI}; }}
            QTabBar QToolButton {{ background: {C.PANEL}; border: 1px solid {C.BORDER}; }}
        """)
        self._light._recolour()
        self._paint_view_buttons()

    def _paint_view_buttons(self) -> None:
        for key, b in self._view_btns.items():
            b.setChecked(key == self._view)
            b.setStyleSheet(btn_css("choice" if key == self._view else "dim", "center"))
            b.setFont(px_font(10, QFont.Weight.DemiBold, mono=True))

    # ── entry point ─────────────────────────────────────────────────────────
    def show_snapshot(self, snap: dict) -> None:
        """Draw a core/studio snapshot. Safe to call as often as it changes."""
        if not snap:
            return
        if snap.get("id") != self._sid:
            self._reset(snap)
        self._folder = snap.get("folder", "") or ""
        self._files = snap.get("files") or {}
        self._finished = snap.get("status") in ("done", "failed")

        for path in snap.get("order") or []:
            if path not in self._order:
                self._order.append(path)
                self._programmatic = True
                self._tabs.addTab(path)
                self._programmatic = False
        self._label_tabs()

        # content that is new since it was last shown goes to the typing queue
        for path in self._order:
            f = self._files.get(path) or {}
            rev = int(f.get("rev", 0))
            if not f.get("code") or rev <= self._shown_rev.get(path, 0):
                continue
            if path == self._typing:
                if rev != self._typing_rev:       # rewritten mid-typing: start over
                    self._begin_typing(path)
            elif path not in self._queue:
                self._queue.append(path)

        self._draw_log(snap)
        self._draw_status(snap)
        self._sync_buttons()
        if self._typing is None:
            self._next_job()
        self._maybe_preview()

    def _reset(self, snap: dict) -> None:
        self._timer.stop()
        self._sid = snap.get("id")
        self._order, self._files = [], {}
        self._shown_rev.clear()
        self._queue.clear()
        self._typing = None
        self._finished = False
        self._auto_previewed = False
        self._programmatic = True
        while self._tabs.count():
            self._tabs.removeTab(0)
        self._programmatic = False
        self._editor.clear()
        self._log.clear()
        self._set_title(snap.get("title", ""))
        self._set_view("code")

    def _set_title(self, text: str) -> None:
        text = (text or "").strip().replace("\n", " ")
        self.set_title(("STUDIO — " + text)[:60] if text else "STUDIO")

    # ── typing the code in ──────────────────────────────────────────────────
    def _next_job(self) -> None:
        while self._queue:
            path = self._queue.popleft()
            f = self._files.get(path) or {}
            if f.get("code") and int(f.get("rev", 0)) > self._shown_rev.get(path, 0):
                self._begin_typing(path)
                return
        self._typing = None
        self._timer.stop()

    def _begin_typing(self, path: str) -> None:
        f = self._files[path]
        self._typing, self._typing_rev = path, int(f.get("rev", 0))
        self._text, self._pos = f.get("code", ""), 0
        self._light.set_language(f.get("lang", "text"))
        self._editor.clear()
        self._select_tab(path)
        if self._view != "code":
            self._set_view("code")
        self._timer.start()

    def _tick(self) -> None:
        if self._typing is None:
            self._timer.stop()
            return
        total = len(self._text)
        # About two seconds for an ordinary file, never more than four, and
        # faster when more files are waiting, so the panel does not fall behind
        # the work it is showing.
        seconds = min(4.0, max(0.8, total / 1200.0)) / (1 + len(self._queue))
        step = max(6, int(total / max(1.0, seconds / (self._timer.interval() / 1000.0))))
        end = min(total, self._pos + step)
        # finish the line being typed, so a tag or word is never cut in half
        nl = self._text.find("\n", end)
        if 0 <= nl - end <= 24:
            end = nl
        cur = self._editor.textCursor()
        cur.movePosition(QTextCursor.MoveOperation.End)
        cur.insertText(self._text[self._pos:end])
        self._editor.setTextCursor(cur)
        self._editor.ensureCursorVisible()
        # follow the new lines down, but never sideways: a long line would
        # scroll the start of every other line out of view
        self._editor.horizontalScrollBar().setValue(0)
        self._pos = end
        if self._pos >= total:
            self._shown_rev[self._typing] = self._typing_rev
            self._typing = None
            self._label_tabs()
            self._next_job()
            self._maybe_preview()

    def _finish_typing_now(self) -> None:
        """Show what is being typed in full (the user asked for another file)."""
        if self._typing is None:
            return
        self._pos = len(self._text)
        self._tick()

    # ── tabs ────────────────────────────────────────────────────────────────
    def _label_tabs(self) -> None:
        self._programmatic = True
        for i, path in enumerate(self._order):
            st = (self._files.get(path) or {}).get("state", "waiting")
            self._tabs.setTabText(i, f"{_MARKS.get(st, '·')} {Path(path).name}")
            self._tabs.setTabToolTip(i, path)
        self._programmatic = False

    def _select_tab(self, path: str) -> None:
        if path in self._order:
            self._programmatic = True
            self._tabs.setCurrentIndex(self._order.index(path))
            self._programmatic = False

    def _on_tab(self, i: int) -> None:
        if self._programmatic or not (0 <= i < len(self._order)):
            return
        path = self._order[i]
        if path == self._typing:
            self._set_view("code")
            return
        f = self._files.get(path) or {}
        if self._typing is not None:
            self._finish_typing_now()
        self._light.set_language(f.get("lang", "text"))
        self._editor.setPlainText(f.get("code", "") or "")
        self._editor.moveCursor(QTextCursor.MoveOperation.Start)
        self._set_view("code")

    def _current_path(self) -> str:
        i = self._tabs.currentIndex()
        return self._order[i] if 0 <= i < len(self._order) else ""

    # ── views ───────────────────────────────────────────────────────────────
    def _set_view(self, key: str) -> None:
        if key == "preview" and not self._page():
            key = "code"
        self._view = key
        if key == "code":
            self._stack.setCurrentWidget(self._editor)
        elif key == "log":
            self._stack.setCurrentWidget(self._log)
        else:
            self._show_preview()
        self._paint_view_buttons()

    def _page(self) -> str:
        """The web page to preview: index.html if there is one, else the first."""
        pages = [p for p in self._order
                 if p.lower().endswith(_WEB_EXT) and (self._files.get(p) or {}).get("code")]
        for p in pages:
            if Path(p).name.lower() == "index.html":
                return p
        return pages[0] if pages else ""

    def _ensure_preview(self) -> None:
        if self._preview is not None:
            return
        if HAVE_WEB:
            try:
                view = QWebEngineView()
                s = view.settings()
                # Pages made for the user load their fonts, libraries and images
                # from the web the way they would in a browser.
                s.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)
                view.setStyleSheet(f"background:{C.WHITE};")
                self._preview, self._preview_is_web = view, True
            except Exception as e:      # noqa: BLE001
                print(f"[Studio] web preview unavailable: {e}")
        if self._preview is None:
            tb = QTextBrowser()
            tb.setOpenLinks(False)
            tb.setStyleSheet(f"QTextBrowser {{ background:#ffffff; color:#111; border:1px solid {C.BORDER}; }}")
            self._preview, self._preview_is_web = tb, False
        old = self._stack.widget(1)
        self._stack.removeWidget(old)
        old.deleteLater()
        self._stack.insertWidget(1, self._preview)

    def _show_preview(self) -> None:
        page = self._page()
        if not page:
            return
        self._ensure_preview()
        self._load_preview(page)
        self._stack.setCurrentWidget(self._preview)

    def _load_preview(self, page: str) -> None:
        f = self._files.get(page) or {}
        path = f.get("abs", "")
        if self._preview_is_web:
            if path and Path(path).exists():
                self._preview.setUrl(QUrl.fromLocalFile(path))
            else:
                self._preview.setHtml(f.get("code", ""))
            self._note.setText("")
        else:
            base = QUrl.fromLocalFile(str(Path(path).parent) + "/") if path else QUrl()
            self._preview.setHtml(f.get("code", ""))
            if base.isValid():
                self._preview.document().setBaseUrl(base)
            self._note.setText("Simple preview — install PyQt6-WebEngine for the full page, "
                               "or press BROWSER.")

    def _maybe_preview(self) -> None:
        """When the work is finished and written out, show the page itself —
        once, so a user who went back to the code is not pulled away again."""
        if (self._finished and self._typing is None and not self._queue
                and not self._auto_previewed and self._page()):
            self._auto_previewed = True
            self._set_view("preview")
        elif self._view == "preview" and self._typing is None and self._page():
            self._load_preview(self._page())

    # ── log and status ──────────────────────────────────────────────────────
    def _draw_log(self, snap: dict) -> None:
        lines = [f"{float(t):6.1f}s  {m}" for t, m in (snap.get("steps") or [])]
        out = (snap.get("output") or "").strip()
        if out:
            lines += ["", "── OUTPUT " + "─" * 30, out]
        text = "\n".join(lines)
        if text != self._log.toPlainText():
            bar = self._log.verticalScrollBar()
            at_end = bar.value() >= bar.maximum() - 4
            self._log.setPlainText(text)
            if at_end:
                bar.setValue(bar.maximum())

    def _draw_status(self, snap: dict) -> None:
        st = snap.get("status", "")
        n = len(self._order)
        if st == "working":
            cur = snap.get("current", "")
            files = {k: v for k, v in (snap.get("files") or {}).items()}
            busy = [p for p, f in files.items() if f.get("state") in ("writing", "fixing")]
            what = Path((busy[-1] if busy else cur) or "").name
            colour, text = C.PRI, f"●  WRITING  {what}" if what else "●  WORKING…"
        elif st == "failed":
            colour, text = C.RED, f"✕  FAILED  ·  {n} file{'s' if n != 1 else ''}"
        else:
            colour, text = C.GREEN, f"✓  DONE  ·  {n} file{'s' if n != 1 else ''}"
        self._status.setStyleSheet(f"color:{colour}; background:transparent;")
        self._status.setText(text)
        self.set_code("LIVE" if st == "working" else "")

    def _sync_buttons(self) -> None:
        page = bool(self._page())
        self._view_btns["preview"].setEnabled(page)
        self._web_btn.setVisible(page)
        self._dir_btn.setVisible(bool(self._folder))
        self._copy_btn.setVisible(bool(self._order))

    # ── actions ─────────────────────────────────────────────────────────────
    def _copy(self) -> None:
        f = self._files.get(self._current_path()) or {}
        if f.get("code"):
            QApplication.clipboard().setText(f["code"])
            self._note.setText(f"Copied {Path(self._current_path()).name}.")

    def _open_page(self) -> None:
        f = self._files.get(self._page()) or {}
        path = f.get("abs", "")
        if path and Path(path).exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))
        else:
            self._note.setText("The page has not been saved to disk yet.")

    def _open_folder(self) -> None:
        if self._folder and Path(self._folder).exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._folder))

    def _close(self) -> None:
        self.hide()
        self.closed.emit()
