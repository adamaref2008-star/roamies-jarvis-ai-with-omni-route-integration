"""gui/omniroute_panel.py — connect OmniRoute and pick combos, with a form.

Opened from the dock's OMNI button (or "open OmniRoute settings"). Qt thread
only; every network call runs on a worker thread and comes back by signal, so
the window never freezes while the gateway is asked something.
"""
from __future__ import annotations

import threading

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (QCheckBox, QComboBox, QDialog, QFormLayout, QHBoxLayout,
                             QLabel, QLineEdit, QPushButton, QVBoxLayout)

from gui.style import btn_css
from gui.theme import C


class OmniRoutePanel(QDialog):
    _models_done = pyqtSignal(object, str)
    _test_done = pyqtSignal(bool, str)

    def __init__(self, parent=None, log=None):
        super().__init__(parent)
        from core import omniroute as om
        self._om = om
        self._log = log or (lambda s: None)
        self.setWindowTitle("OmniRoute — combos")
        self.setModal(False)
        self.setMinimumWidth(520)
        self.setStyleSheet(f"""
            QDialog {{ background: {C.BG}; border: 1px solid {C.PRI_DIM}; }}
            QLabel {{ color: {C.TEXT}; }}
            QLineEdit, QComboBox {{ background: {C.PANEL2}; color: {C.WHITE};
                border: 1px solid {C.BORDER_A}; padding: 4px 6px; min-height: 22px; }}
            QComboBox QAbstractItemView {{ background: {C.PANEL}; color: {C.WHITE};
                selection-background-color: {C.PRI_GHO}; }}
            QCheckBox {{ color: {C.TEXT}; }}
        """)
        s = om.settings()
        lay = QVBoxLayout(self)
        head = QLabel("<b>OMNIROUTE</b> — one local gateway, many models. A <i>combo</i> "
                      "is a named pool with fallback: send its name as the model.")
        head.setWordWrap(True)
        lay.addWidget(head)

        form = QFormLayout()
        self.url = QLineEdit(s["url"])
        self.key = QLineEdit(s["key"])
        self.key.setEchoMode(QLineEdit.EchoMode.Password)
        self.key.setPlaceholderText("Dashboard → API Keys (leave empty if auth is off)")
        form.addRow("Address", self.url)
        form.addRow("API key", self.key)
        self.boxes: dict[str, QComboBox] = {}
        labels = {"main": "Main combo", "fast": "Fast jobs", "smart": "Reasoning",
                  "coding": "Coding && websites", "vision": "Pictures / camera"}
        for t in om.TIERS:
            cb = QComboBox()
            cb.setEditable(True)
            if t != "main":
                cb.addItem("")              # empty = use the main combo
            for a in om.AUTO_COMBOS:
                cb.addItem(a)
            cb.setCurrentText(s[t] or ("auto" if t == "main" else ""))
            self.boxes[t] = cb
            form.addRow(labels[t], cb)
        lay.addLayout(form)

        self.first = QCheckBox("Ask OmniRoute before Gemini (recommended)")
        self.first.setChecked(s["first"] or not s["connected"])
        self.coding = QCheckBox("Use it for the coding agent too")
        self.coding.setChecked(s["coding_on"] or not s["connected"])
        lay.addWidget(self.first)
        lay.addWidget(self.coding)

        try:
            from memory.config_manager import load_api_keys
            has_key = bool(load_api_keys().get("gemini_api_key"))
        except Exception:
            has_key = False
        roles = QLabel(
            "<b>How they share the work:</b> your <b>Gemini key</b> runs the live voice conversation"
            + (" ✓" if has_key else " (no key set — add one in Setup)") +
            ". <b>OmniRoute</b> handles background thinking, coding, websites, drawings and pictures. "
            "If OmniRoute is closed or busy, Gemini takes over instantly; when it is back, it is used "
            "again straight away. You can also add your Gemini key inside OmniRoute so its combos can use it.")
        roles.setWordWrap(True)
        lay.addWidget(roles)
        self.status = QLabel("Connected." if s["connected"] else "Not connected yet.")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)

        row = QHBoxLayout()
        for text, kind, fn in (("REFRESH COMBOS", "dim", self._refresh),
                               ("TEST", "dim", self._test),
                               ("DISCONNECT", "dim", self._disconnect),
                               ("SAVE && CONNECT", "primary", self._save)):
            b = QPushButton(text)
            b.setStyleSheet(btn_css(kind, "center"))
            b.setMinimumHeight(30)
            b.clicked.connect(fn)
            row.addWidget(b)
        lay.addLayout(row)

        self._models_done.connect(self._on_models)
        self._test_done.connect(self._on_test)
        self._refresh()

    # ── actions ──────────────────────────────────────────────────────────────
    def _refresh(self):
        self.status.setText("Asking OmniRoute for its combos…")
        url, key = self.url.text().strip(), self.key.text().strip()

        def work():
            models, err = self._om.list_models(url=url, key=key, refresh=True)
            self._models_done.emit(models, err)
        threading.Thread(target=work, daemon=True).start()

    def _on_models(self, models, err):
        if err:
            self.status.setText(err)
            return
        combos = [m["id"] for m in models if m["combo"]]
        plain = [m["id"] for m in models if not m["combo"]]
        for t, cb in self.boxes.items():
            cur = cb.currentText()
            cb.blockSignals(True)
            cb.clear()
            if t != "main":
                cb.addItem("")
            for name in combos + plain:
                cb.addItem(name)
            cb.setCurrentText(cur)
            cb.blockSignals(False)
        self.status.setText(f"{len(combos)} combos and {len(plain)} models available.")

    def _test(self):
        self.status.setText("Testing…")
        url, key = self.url.text().strip(), self.key.text().strip()
        model = self.boxes["main"].currentText().strip() or "auto"

        def work():
            ok, msg = self._om.test(url=url, key=key, model=model)
            self._test_done.emit(ok, msg)
        threading.Thread(target=work, daemon=True).start()

    def _on_test(self, ok, msg):
        self.status.setText(("✓ " if ok else "✗ ") + msg)

    def _save(self):
        combos = {t: cb.currentText().strip() for t, cb in self.boxes.items() if t != "main"}
        r = self._om.save(url=self.url.text().strip(), key=self.key.text().strip(),
                          main=self.boxes["main"].currentText().strip() or "auto",
                          combos=combos, first=self.first.isChecked(),
                          coding_on=self.coding.isChecked())
        if r == "ok":
            self.status.setText("Saved. JARVIS now thinks through OmniRoute.")
            self._log("SYS: OmniRoute connected — main combo "
                      + (self.boxes["main"].currentText().strip() or "auto"))
            self._test()
        else:
            self.status.setText(r)

    def _disconnect(self):
        r = self._om.disconnect()
        self.status.setText("Disconnected — back to Gemini only." if r == "ok" else r)
        self._log("SYS: OmniRoute disconnected.")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.close()
            return
        super().keyPressEvent(e)
