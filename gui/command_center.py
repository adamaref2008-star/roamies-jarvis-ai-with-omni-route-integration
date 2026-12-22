"""
gui/command_center.py — ULTRON / JARVIS COMMAND CENTER: everything he is doing, in one window.

    Overview      the four systems, what's active, what needs you, live activity
    Intelligence  models, persona, voice, memory
    Companions    Sentinel, Focus, Navigator, Pilot, Recall, Professor, Examiner,
                  The Engineer, Roamie — state and controls
    PC Control    Navigator's goal, its plan ticking off, every action it took
    Evolution     version, updates, rollback, The Engineer's proposals (approve /
                  discard), Phoenix health
    Council       the current mission: every agent's task, status and output
    Workshop      the apps the Forge built for you: open, change, folder
    Study Center  lectures, mastery table, cards due, exam scores
    Security      the safety rules, approvals asked and given, what is stored
                  where (and a button to clear it), what is protected
    Activity      the live stream of everything he logs

Opened with the COMMAND dock button, F9, the Ultron menu, or "show me what
you're doing". It reads state on a worker thread every 2 seconds and never
blocks the HUD; every button goes through the same tools voice commands use,
so their confirmations and limits apply here too.
"""
from __future__ import annotations

import html
import shutil
import threading
import time

from PyQt6.QtCore import Qt, QTimer, pyqtSignal
from PyQt6.QtWidgets import (QComboBox, QFileDialog, QFrame, QHBoxLayout, QInputDialog, QLabel,
                             QMessageBox, QPushButton, QScrollArea, QStackedWidget, QVBoxLayout,
                             QWidget)

from gui.command_widgets import Backdrop, Emblem, Systems
from gui.theme import C

SECTIONS = ["Overview", "Intelligence", "Companions", "PC Control", "Council", "Workshop", "Evolution",
            "Study Center", "Security", "Activity"]
GOOD, WARN, BAD = "#00ff88", "#ffb547", "#ff3355"
ICONS = ("◈", "✦", "❖", "⌖", "⬡", "⚒", "⟳", "✎", "⛨", "≋")          # one per section, in order


def esc(s) -> str:
    return html.escape(str(s if s is not None else ""))


def dot(color: str) -> str:
    return f"<span style='color:{color}'>●</span>"


def ago(t: float) -> str:
    if not t:
        return "never"
    d = time.time() - t
    if d < 90:
        return "just now"
    if d < 3600:
        return f"{int(d // 60)} min ago"
    if d < 86400:
        return f"{int(d // 3600)} h ago"
    return f"{int(d // 86400)} d ago"


class Card(QFrame):
    """A titled panel whose body is rich text, plus optional buttons."""

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("card")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 12)
        lay.setSpacing(6)
        self.title = QLabel(title.upper())
        self.title.setObjectName("cardTitle")
        self.body = QLabel("…")
        self.body.setTextFormat(Qt.TextFormat.RichText)
        self.body.setWordWrap(True)
        self.body.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.body.setObjectName("cardBody")
        self.buttons = QHBoxLayout()
        self.buttons.setSpacing(6)
        self.body.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        lay.addWidget(self.title)
        lay.addWidget(self.body)
        lay.addLayout(self.buttons)
        lay.addStretch(1)

    def set(self, html_text: str) -> None:
        if self.body.text() != html_text:
            self.body.setText(html_text)

    def button(self, text: str, fn, kind: str = "") -> QPushButton:
        b = QPushButton(text)
        b.setObjectName("danger" if kind == "danger" else "act")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(fn)
        self.buttons.addWidget(b)
        return b

    def end_buttons(self) -> None:
        self.buttons.addStretch(1)


class CommandCenter(QWidget):
    _data = pyqtSignal(object)

    def __init__(self, run_tool, say=None, parent=None, actions=None):
        super().__init__(parent, Qt.WindowType.Window)
        self._run = run_tool               # (name, params, speak) — runs off the Qt thread
        self._say = say or (lambda s: None)
        self._actions = actions or {}      # window-level actions: roamie toggle, omniroute, settings
        self._busy = False
        self._accent = ""
        self.setWindowTitle("Command Center — Mark LVIII")
        self.resize(1180, 760)
        self.setMinimumSize(900, 560)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # header
        head = QFrame()
        head.setObjectName("head")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(20, 10, 20, 10)
        hl.addWidget(Emblem())
        hl.addSpacing(12)
        self.h_name = QLabel("ULTRON")
        self.h_name.setObjectName("hName")
        sub = QLabel("COMMAND CENTER  ·  MK LVIII")
        sub.setObjectName("hSub")
        col = QVBoxLayout()
        col.setSpacing(0)
        col.addWidget(self.h_name)
        col.addWidget(sub)
        hl.addLayout(col)
        hl.addStretch(1)
        self.h_clock = QLabel("")
        self.h_clock.setObjectName("hClock")
        hl.addWidget(self.h_clock)
        hl.addSpacing(18)
        self.h_state = QLabel("● SYSTEM ONLINE")
        self.h_state.setObjectName("hState")
        self.h_state.setFixedHeight(30)
        hl.addWidget(self.h_state)
        stop = QPushButton("■  STOP EVERYTHING")
        stop.setObjectName("danger")
        stop.setCursor(Qt.CursorShape.PointingHandCursor)
        stop.setToolTip("Stops Navigator, Pilot, The Engineer and any exam at once")
        stop.clicked.connect(self._stop_all)
        hl.addWidget(stop)
        root.addWidget(head)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        nav = QFrame()
        nav.setObjectName("nav")
        nl = QVBoxLayout(nav)
        nl.setContentsMargins(10, 14, 10, 14)
        nl.setSpacing(4)
        self._nav_btns = []
        for i, name in enumerate(SECTIONS):
            b = QPushButton(f"{ICONS[i]}   {name.upper()}")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setCheckable(True)
            b.setObjectName("navBtn")
            b.clicked.connect(lambda _c, i=i: self.show_section(i))
            nl.addWidget(b)
            self._nav_btns.append(b)
        nl.addStretch(1)
        self.n_foot = QLabel("")
        self.n_foot.setObjectName("navFoot")
        self.n_foot.setWordWrap(True)
        nl.addWidget(self.n_foot)
        nav.setFixedWidth(206)
        body.addWidget(nav)
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        root.addLayout(body, 1)

        self.cards: dict[str, Card] = {}
        self._build_pages()
        self._data.connect(self._render)
        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(2000)
        self._restyle()
        self.show_section(0)
        self.refresh()

    # ── layout ───────────────────────────────────────────────────────────────
    def _page(self, cards: list[list[tuple[str, str]]]) -> QWidget:
        """cards: rows of (key, title)."""
        inner = Backdrop()
        inner.setObjectName("page")
        v = QVBoxLayout(inner)
        v.setContentsMargins(16, 16, 16, 16)
        v.setSpacing(12)
        for row in cards:
            h = QHBoxLayout()
            h.setSpacing(12)
            for key, title in row:
                if key == "ov_sys":                      # painted tiles, not a text panel
                    self.cards[key] = Systems()
                    h.addWidget(self.cards[key], 1)
                    continue
                c = Card(title)
                self.cards[key] = c
                h.addWidget(c, 1)
            v.addLayout(h)
        v.addStretch(1)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setWidget(inner)
        sc.setFrameShape(QFrame.Shape.NoFrame)
        return sc

    def _build_pages(self) -> None:
        pages = [
            [[("ov_sys", "Systems")], [("ov_active", "Active operations"), ("ov_alerts", "Needs you")],
             [("ov_now", "What he's observing")], [("ov_feed", "Latest activity")]],
            [[("in_models", "Models"), ("in_persona", "Persona & memory")]],
            [[("co_list", "Companions")], [("co_ctrl", "Controls")]],
            [[("pc_goal", "Navigator")], [("pc_plan", "Plan"), ("pc_log", "Actions taken")]],
            [[("cn_mission", "Mission")], [("cn_tasks", "The agents' work")], [("cn_hist", "Past missions")]],
            [[("ws_apps", "Built for you")], [("ws_status", "The Forge")]],
            [[("ev_ver", "Version & updates"), ("ev_phx", "Phoenix — health")],
             [("ev_prop", "The Engineer — proposals")], [("ev_hist", "History")]],
            [[("st_sum", "Overview"), ("st_ex", "Exam scores")], [("st_mast", "Mastery (from your answers)")],
             [("st_lec", "Lecture library")]],
            [[("se_rules", "Safety rules"), ("se_appr", "Approvals")], [("se_store", "What is stored")],
             [("se_prot", "Protected from The Engineer")]],
            [[("ac_feed", "Live activity")]],
        ]
        for p in pages:
            self.stack.addWidget(self._page(p))
        c = self.cards
        c["ov_active"].button("Pause suggestions 1 h", lambda: self._tool("sentinel", {"action": "quiet", "minutes": 60}))
        c["ov_active"].end_buttons()
        c["in_models"].button("OmniRoute & combos…", lambda: self._act("omniroute"))
        c["in_models"].button("Settings…", lambda: self._act("settings"))
        c["in_models"].end_buttons()
        cc = c["co_ctrl"]
        cc.button("Sentinel on/off", self._toggle_sentinel)
        cc.button("Focus 60 min", lambda: self._tool("focus", {"action": "start", "minutes": 60}, True))
        cc.button("End focus", lambda: self._tool("focus", {"action": "stop"}, True))
        cc.button("Roamie (F8)", lambda: self._act("roamie"))
        cc.button("Quiz me", lambda: self._tool("recall", {"action": "quiz"}, True))
        cc.end_buttons()
        g = c["pc_goal"]
        g.button("Give Navigator a goal…", self._ask_goal)
        g.button("Continue", lambda: self._tool("navigator", {"action": "resume"}, True))
        g.button("Stop", lambda: self._tool("navigator", {"action": "stop"}, True), "danger")
        g.end_buttons()
        m = c["cn_mission"]
        m.button("Give the council a goal…", self._ask_council)
        m.button("Resume", lambda: self._tool("council", {"action": "resume"}, True))
        m.button("Cancel", lambda: self._tool("council", {"action": "cancel"}, True), "danger")
        m.end_buttons()
        w = c["ws_status"]
        w.button("Build something…", self._ask_forge)
        self.app_pick = QComboBox()
        self.app_pick.setMinimumWidth(220)
        w.buttons.addWidget(self.app_pick)
        w.button("Open", lambda: self.app_pick.currentText() and self._tool("forge", {"action": "open", "app": self.app_pick.currentText()}))
        w.button("Change it…", self._ask_forge_update)
        w.button("Open folder", self._open_forge_folder)
        w.end_buttons()
        v = c["ev_ver"]
        v.button("Check for updates", lambda: self._tool("evolution", {"action": "check"}, True))
        v.button("Install update", lambda: self._tool("evolution", {"action": "install"}, True))
        v.button("Roll back last change", self._rollback, "danger")
        self.channel = QComboBox()
        self.channel.addItems(["auto", "ask", "off"])
        self.channel.setToolTip("Updates: install by themselves · ask first · off")
        self.channel.activated.connect(lambda _i: self._tool("evolution", {"action": "channel",
                                                                          "value": self.channel.currentText()}))
        v.buttons.addWidget(self.channel)
        v.end_buttons()
        pr = c["ev_prop"]
        pr.button("Ask The Engineer to improve something…", self._ask_engineer)
        self.prop_pick = QComboBox()
        self.prop_pick.setMinimumWidth(260)
        pr.buttons.addWidget(self.prop_pick)
        pr.button("Approve…", self._approve)
        pr.button("Discard", self._discard, "danger")
        pr.end_buttons()
        s = c["st_sum"]
        s.button("Add lecture folder…", self._add_lectures)
        s.button("Quiz me", lambda: self._tool("recall", {"action": "quiz"}, True))
        s.button("Mock exam", lambda: self._tool("examiner", {"action": "start", "topic": "weak"}, True))
        s.end_buttons()
        self.store_pick = QComboBox()
        st = c["se_store"]
        st.buttons.addWidget(self.store_pick)
        st.button("Clear this data…", self._clear_store, "danger")
        st.end_buttons()

    def show_section(self, i) -> None:
        if isinstance(i, str):
            key = i.lower()
            i = next((k for k, n in enumerate(SECTIONS) if key in n.lower()), 0)
        self.stack.setCurrentIndex(i)
        for k, b in enumerate(self._nav_btns):
            b.setChecked(k == i)

    def _restyle(self) -> None:
        if self._accent == C.PRI:
            return
        self._accent = C.PRI
        self.setStyleSheet(f"""
            QWidget {{ background: {C.BG}; color: {C.TEXT}; font-size: 13px; }}
            #head {{ background: {C.PANEL}; border-bottom: 1px solid {C.BORDER_B}; }}
            #head QLabel, #nav QLabel {{ background: transparent; }}
            #hName {{ color: {C.PRI}; font-size: 22px; font-weight: 600; letter-spacing: 6px; }}
            #hSub {{ color: {C.TEXT_DIM}; font-size: 11px; letter-spacing: 3px; }}
            #head {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {C.PANEL2}, stop:0.5 {C.PANEL},
                     stop:1 {C.PANEL2}); border-bottom: 2px solid {C.PRI_DIM}; }}
            #hState {{ color: {GOOD}; font-size: 12px; letter-spacing: 2px; padding: 6px 14px; margin-right: 10px;
                       border: 1px solid {C.BORDER_B}; border-radius: 13px; background: {C.PANEL2}; }}
            #hClock {{ color: {C.WHITE}; font-size: 22px; letter-spacing: 3px; }}
            #nav {{ background: {C.PANEL}; border-right: 1px solid {C.BORDER}; }}
            #navBtn {{ background: transparent; color: {C.TEXT_MED}; border: 1px solid transparent;
                       border-radius: 8px; text-align: left; padding: 10px 12px; font-size: 12px;
                       letter-spacing: 2px; }}
            #navBtn:hover {{ color: {C.WHITE}; background: {C.PRI_GHO}; border-color: {C.BORDER}; }}
            #navBtn:checked {{ color: {C.WHITE}; border: 1px solid {C.PRI}; border-left: 4px solid {C.PRI};
                       background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {C.PRI_GHO}, stop:1 {C.PANEL}); }}
            #navFoot {{ color: {C.TEXT_DIM}; font-size: 11px; }}
            #card {{ background: qlineargradient(x1:0, y1:0, x2:1, y2:1, stop:0 {C.PANEL2}, stop:1 {C.PANEL});
                     border: 1px solid {C.BORDER}; border-top: 2px solid {C.PRI_DIM}; border-radius: 10px; }}
            #card:hover {{ border-color: {C.BORDER_B}; border-top-color: {C.PRI}; }}
            #cardTitle {{ color: {C.PRI}; font-size: 12px; font-weight: 600; letter-spacing: 3px;
                          background: transparent; padding-bottom: 4px; }}
            #cardBody {{ color: {C.WHITE}; background: transparent; line-height: 150%; }}
            QPushButton#act {{ background: {C.PRI_GHO}; color: {C.PRI}; border: 1px solid {C.BORDER_B};
                               border-radius: 8px; padding: 7px 14px; }}
            QPushButton#act:hover {{ border-color: {C.PRI}; color: {C.WHITE}; background: {C.PRI_DIM}; }}
            QPushButton#danger {{ background: #2a0610; color: #ff6b80; border: 1px solid #7a1828;
                                  border-radius: 8px; padding: 7px 14px; }}
            QPushButton#danger:hover {{ border-color: #ff3355; color: #ffd0d6; }}
            QComboBox {{ background: {C.PANEL}; color: {C.WHITE}; border: 1px solid {C.BORDER_A};
                         padding: 3px 8px; border-radius: 4px; }}
            QScrollArea {{ background: {C.BG}; }}
            QScrollBar:vertical {{ background: {C.BG}; width: 8px; }}
            QScrollBar::handle:vertical {{ background: {C.BORDER_B}; border-radius: 4px; }}
        """)

    # ── data ─────────────────────────────────────────────────────────────────
    def refresh(self) -> None:
        if self._busy or not self.isVisible():
            return
        self._busy = True

        def work():
            try:
                from core import command_center
                data = command_center.snapshot()
            except Exception as e:
                data = {"error": str(e)}
            self._data.emit(data)
        threading.Thread(target=work, daemon=True, name="command-center").start()

    def _render(self, d: dict) -> None:
        self._busy = False
        self._restyle()
        if "error" in d:
            self.cards["ov_sys"].set(f"<span style='color:{BAD}'>Couldn't read the systems: {esc(d['error'])}</span>")
            return
        ov, intel, comps = d.get("overview", {}), d.get("intelligence", {}), d.get("companions", [])
        pc, evo, st, sec = d.get("pc", {}), d.get("evolution", {}), d.get("study", {}), d.get("security", {})
        persona = ov.get("persona", "JARVIS")
        self.h_name.setText(" ".join(persona.upper()))
        self.h_clock.setText(time.strftime("%H:%M"))
        alerts = ov.get("alerts", [])
        need = [a for a in alerts if a["level"] == "action"]
        self.h_state.setText(f"● {len(need)} WAITING FOR YOU" if need else "● SYSTEM ONLINE")
        self.h_state.setStyleSheet(f"color: {WARN if need else GOOD}")
        ver = evo.get("version") or "unknown"
        self.n_foot.setText(f"{persona} · " + (f"v{ver}" if ver != "unknown" else "version unknown")
                            + f"\nupdated {time.strftime('%H:%M:%S')}")

        # overview
        due, waiting = st.get("due", 0), len(need)
        self.cards["ov_sys"].show_systems(ov.get("systems", []), [
            ("waiting for you", waiting, WARN if waiting else None),
            ("cards due", due, WARN if due else None),
            ("lectures", len(st.get("lectures", [])), None),
            ("memories", intel.get("memories", 0), None)])
        act = ov.get("active", [])
        self.cards["ov_active"].set("<br>".join(
            f"{dot(GOOD)} <b>{esc(a['name'])}</b> — {esc(a['state'])}<br><span style='color:{C.TEXT_DIM}'>"
            f"{esc(a['detail'])[:160]}</span>" for a in act) or f"<span style='color:{C.TEXT_DIM}'>Nothing running. "
                                                               "Sentinel is listening for context.</span>")
        col = {"action": WARN, "warn": BAD, "info": C.PRI}
        self.cards["ov_alerts"].set("<br>".join(f"{dot(col.get(a['level'], C.PRI))} {esc(a['text'])}" for a in alerts)
                                    or f"{dot(GOOD)} Nothing needs you.")
        self.cards["ov_now"].set(esc(ov.get("now") or "No context yet — Sentinel starts with the app on Windows."))
        self._feed(self.cards["ov_feed"], ov.get("activity", [])[-10:])

        # intelligence
        self.cards["in_models"].set("<br>".join(
            f"{dot(GOOD if m['ok'] else WARN)} <b>{esc(m['name'])}</b> — {esc(m['role'])}" for m in intel.get("models", []))
            or f"{dot(BAD)} No model configured: add a Gemini key or connect OmniRoute.")
        self.cards["in_persona"].set(f"Persona: <b>{esc(intel.get('persona'))}</b><br>Voice: {esc(intel.get('voice'))}"
                                     f"<br>Long-term memories: {intel.get('memories', 0)}")

        # companions
        idle = ("idle", "ready", "nothing due", "hidden", "off")
        self.cards["co_list"].set("<table width='100%'>" + "".join(
            f"<tr><td style='padding:4px 10px 4px 0'>{dot(C.TEXT_DIM if c['state'] in idle else GOOD)} "
            f"<b>{esc(c['name'])}</b></td><td style='color:{C.TEXT_DIM};padding-right:10px'>{esc(c['role'])}</td>"
            f"<td style='color:{C.PRI};padding-right:10px'>{esc(c['state'])}</td>"
            f"<td style='color:{C.TEXT_MED}'>{esc(c['detail'])[:140]}</td></tr>" for c in comps) + "</table>")
        self.cards["co_ctrl"].set("Quick controls. Everything here is also a sentence you can say.")

        # pc control
        q = f"<br><span style='color:{WARN}'>It asked: {esc(pc.get('question'))}</span>" if pc.get("question") else ""
        self.cards["pc_goal"].set(
            (f"<b>{esc(pc.get('goal'))}</b><br>Status: <span style='color:{C.PRI}'>{esc(pc.get('status'))}</span>{q}"
             if pc.get("goal") else "No goal yet. Try: <i>prepare my PC for studying anatomy</i>.")
            + ("" if pc.get("windows_only_ok") else f"<br><span style='color:{WARN}'>Navigator needs Windows "
               f"({esc(pc.get('platform'))}).</span>"))
        marks = {"done": (GOOD, "✓"), "doing": (C.PRI, "▶"), "todo": (C.TEXT_DIM, "○"), "skipped": (C.TEXT_DIM, "–")}
        self.cards["pc_plan"].set("<br>".join(
            f"<span style='color:{marks.get(s['status'], marks['todo'])[0]}'>{marks.get(s['status'], marks['todo'])[1]}</span> "
            f"{i + 1}. {esc(s['step'])}" for i, s in enumerate(pc.get("plan", []))) or "—")
        self.cards["pc_log"].set("<br>".join(
            f"<span style='color:{C.TEXT_DIM}'>{esc(a['t'])}</span> <b>{esc(a['what'])}</b> → {esc(a['result'])}"
            for a in reversed(pc.get("actions", [])[-14:])) or "Nothing done yet.")

        # council
        cn = d.get("council", {})
        cmark = {"done": (GOOD, "✓"), "working": (C.PRI, "▶"), "waiting": (C.TEXT_DIM, "○"), "failed": (BAD, "✕")}
        self.cards["cn_mission"].set(
            (f"<b>{esc(cn.get('title'))}</b> — <span style='color:{C.PRI}'>{esc(cn.get('status'))}</span><br>"
             f"<span style='color:{C.TEXT_DIM}'>{esc(cn.get('goal'))[:300]}</span>"
             + (f"<br>Report: {esc(cn.get('report'))}" if cn.get("report") else ""))
            if cn.get("goal") else "No mission yet. Try: <i>prepare a presentation about the brachial plexus</i>.")
        self.cards["cn_tasks"].set("<br><br>".join(
            f"<span style='color:{cmark.get(t['status'], cmark['waiting'])[0]}'>{cmark.get(t['status'], cmark['waiting'])[1]}</span> "
            f"<b>{esc(t['agent'].capitalize())}</b> — {esc(t['task'])}"
            + (f"<br><span style='color:{C.TEXT_DIM}'>{esc(t['output'])[:260]}</span>" if t.get("output") else "")
            for t in cn.get("tasks", [])) or "—")
        self.cards["cn_hist"].set("<br>".join(f"{esc(h['title'])} — {esc(h['status'])} ({ago(h['when'])})"
                                              for h in cn.get("history", [])) or "None yet.")
        # workshop
        ws = d.get("workshop", {})
        self.cards["ws_apps"].set("<br><br>".join(
            f"<b>{esc(a['name'])}</b> <span style='color:{C.TEXT_DIM}'>({'web app' if a['kind'] == 'web' else 'Python tool'}"
            f"{', v' + str(a['versions'] + 1) if a['versions'] else ''}, {ago(a['updated'])})</span><br>{esc(a['summary'])[:240]}"
            for a in ws.get("apps", [])) or "Nothing built yet. Try: <i>build me an app that tracks my assignments</i>.")
        self.cards["ws_status"].set(f"{esc(ws.get('status'))}<br><span style='color:{C.TEXT_DIM}'>Apps live in "
                                    f"{esc(ws.get('folder'))}</span>")
        names = [a["name"] for a in ws.get("apps", [])]
        if [self.app_pick.itemText(i) for i in range(self.app_pick.count())] != names:
            cur = self.app_pick.currentText()
            self.app_pick.clear()
            self.app_pick.addItems(names)
            if cur in names:
                self.app_pick.setCurrentText(cur)
        self._forge_folder = ws.get("folder", "")

        # evolution
        if self.channel.currentText() != evo.get("channel") and not self.channel.view().isVisible():
            self.channel.setCurrentText(evo.get("channel", "auto"))
        off = "" if evo.get("launcher") else f"<br><span style='color:{WARN}'>Started without launcher.py — no automatic updates or rollback.</span>"
        offer = f"<br>{dot(WARN)} Update available: {esc(evo['offer'].get('message', ''))}" if evo.get("offer") else ""
        pend = f"<br>{dot(C.PRI)} Verifying the last install…" if evo.get("pending") else ""
        self.cards["ev_ver"].set(f"Version <b>{esc(evo.get('version'))}</b> · updates <b>{esc(evo.get('channel'))}</b>"
                                 f" · last checked {ago(evo.get('last_check', 0))}{offer}{pend}{off}")
        issues = evo.get("issues", [])
        self.cards["ev_phx"].set(esc(evo.get("phoenix", "")) + ("" if issues else f"<br>{dot(GOOD)} No problems this week."))
        props = evo.get("proposals", [])
        open_props = [p for p in props if p.get("status") == "proposed"]
        cur = self.prop_pick.currentData()
        self.prop_pick.blockSignals(True)
        self.prop_pick.clear()
        for p in open_props:
            self.prop_pick.addItem(f"{p['title'][:50]} ({p['risk']})", p["id"])
        if cur:
            i = self.prop_pick.findData(cur)
            if i >= 0:
                self.prop_pick.setCurrentIndex(i)
        self.prop_pick.blockSignals(False)
        self.cards["ev_prop"].set("<br>".join(
            f"{dot(WARN if p['status'] == 'proposed' else GOOD if p['status'] == 'installed' else C.TEXT_DIM)} "
            f"<b>{esc(p['title'])}</b> — {esc(p['status'])}, risk {esc(p['risk'])}, {len(p.get('files', []))} files"
            f"<br><span style='color:{C.TEXT_DIM}'>{esc(p.get('summary', ''))[:260]}</span>" for p in reversed(props))
            or "No proposals yet. The Engineer works in an isolated copy and only installs after you approve.")
        self.cards["ev_hist"].set("<br>".join(
            f"<span style='color:{C.TEXT_DIM}'>{time.strftime('%d %b %H:%M', time.localtime(h['time']))}</span> "
            f"<b>{esc(h['kind'])}</b> — {esc(h['label'])}" for h in evo.get("history", [])) or "No installs yet.")

        # study
        m = st.get("mastery", [])
        counts = {}
        for r in m:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        self.cards["st_sum"].set(f"{len(st.get('lectures', []))} lectures · {st.get('cards', 0)} cards · "
                                 f"<b style='color:{WARN if st.get('due') else GOOD}'>{st.get('due', 0)} due now</b><br>"
                                 + " · ".join(f"{esc(k)}: {v}" for k, v in counts.items()))
        self.cards["st_ex"].set("<br>".join(
            f"<b style='color:{GOOD if e['score'] >= 70 else WARN if e['score'] >= 50 else BAD}'>{e['score']}%</b> "
            f"{esc(e['title'])} ({e['n']} q, {ago(e['when'])})" for e in st.get("exams", [])) or "No exams yet.")
        scol = {"Mastered": GOOD, "Learning": C.PRI, "Needs revision": WARN, "Weak": BAD,
                "Read, not tested": WARN, "Not tested yet": C.TEXT_DIM}
        self.cards["st_mast"].set("<table width='100%'><tr style='color:" + C.TEXT_DIM + "'><td>Topic</td><td>Status</td>"
                                  "<td>Accuracy</td><td>Due</td><td>Read</td></tr>" + "".join(
            f"<tr><td style='padding:3px 12px 3px 0'>{esc(r['topic'])}</td>"
            f"<td style='color:{scol.get(r['status'], C.TEXT)}'>{esc(r['status'])}</td>"
            f"<td>{'' if r['accuracy'] is None else str(r['accuracy']) + '%'}</td><td>{r['due']}</td>"
            f"<td>{r['minutes_read']} min</td></tr>" for r in m[:40]) + "</table>" if m else
            "Nothing yet. Make flashcards from a lecture, or let Sentinel see you study.")
        self.cards["st_lec"].set(" · ".join(f"{esc(l['title'])} <span style='color:{C.TEXT_DIM}'>({l['pages']}p)</span>"
                                            for l in st.get("lectures", [])) or "Empty. Add your lecture folder.")

        # security
        self.cards["se_rules"].set("<br>".join(f"{dot(GOOD)} {esc(r)}" for r in sec.get("rules", []))
                                   + (f"<br><br>{dot(WARN)} <b>Waiting for your CONFIRM:</b> {esc(sec['pending'])}"
                                      if sec.get("pending") else ""))
        self.cards["se_appr"].set("<br>".join(
            f"<span style='color:{C.TEXT_DIM}'>{esc(a['t'])}</span> {esc(a['title'])} — "
            f"<span style='color:{GOOD if a['result'] == 'approved' else WARN}'>{esc(a['result'])}</span>"
            for a in reversed(sec.get("approvals", []))) or "No approvals asked yet.")
        stores = sec.get("stores", [])
        self.cards["se_store"].set("<br>".join(f"<b>{esc(s['name'])}</b> — {esc(s['what'])} "
                                               f"<span style='color:{C.TEXT_DIM}'>({esc(s['path'])}, {s['kb']} KB)</span>"
                                               for s in stores) + "<br><span style='color:" + C.TEXT_DIM +
                                   "'>All of it stays on this PC.</span>")
        if self.store_pick.count() != len(stores):
            self.store_pick.clear()
            for s in stores:
                self.store_pick.addItem(s["name"], s["path"])
        self.cards["se_prot"].set(esc(", ".join(sec.get("protected", []))))

        self._feed(self.cards["ac_feed"], ov.get("activity", []))

    def _feed(self, card: Card, rows) -> None:
        col = {"ERR": BAD, "NAV": C.PRI, "PILOT": C.PRI, "SYS": C.TEXT_MED, "YOU": C.WHITE}
        card.set("<br>".join(
            f"<span style='color:{C.TEXT_DIM}'>{time.strftime('%H:%M:%S', time.localtime(r['t']))}</span> "
            f"<span style='color:{col.get(r['kind'], C.TEXT_MED)}'>{esc(r['kind'])}</span> {esc(r['text'])}"
            for r in reversed(rows)) or "Quiet so far.")

    # ── actions ──────────────────────────────────────────────────────────────
    def _tool(self, name: str, params: dict, speak: bool = False) -> None:
        try:
            self._run(name, params, speak)
        except Exception as e:
            QMessageBox.warning(self, "Command Center", f"{name} failed: {e}")
        QTimer.singleShot(800, self.refresh)

    def _act(self, key: str) -> None:
        fn = self._actions.get(key)
        if callable(fn):
            fn()

    def _stop_all(self) -> None:
        self._tool("game_pilot", {"action": "stop"})
        self._tool("navigator", {"action": "stop"})
        self._tool("pilot", {"action": "stop"})
        self._tool("evolution", {"action": "cancel"})
        self._tool("council", {"action": "cancel"})
        self._tool("forge", {"action": "cancel"})
        try:
            from core.study import examiner
            if examiner.active():
                self._tool("examiner", {"action": "stop"})
        except Exception:
            pass

    def _toggle_sentinel(self) -> None:
        from core import sentinel
        self._tool("sentinel", {"action": "off" if sentinel.state().get("on") else "on"}, True)

    def _ask_goal(self) -> None:
        goal, ok = QInputDialog.getText(self, "Navigator", "What should I get done on your PC?")
        if ok and goal.strip():
            self._tool("navigator", {"goal": goal.strip()}, True)

    def _ask_engineer(self) -> None:
        goal, ok = QInputDialog.getText(self, "The Engineer",
                                        "What should I get better at, or fix?\n(I'll work in a copy, test it, "
                                        "and ask before installing anything.)")
        if ok and goal.strip():
            self._tool("evolution", {"action": "improve", "goal": goal.strip()}, True)

    def _ask_council(self) -> None:
        goal, ok = QInputDialog.getText(self, "The Council", "What should the council take on?")
        if ok and goal.strip():
            self._tool("council", {"goal": goal.strip()}, True)

    def _ask_forge(self) -> None:
        req, ok = QInputDialog.getText(self, "The Forge", "What should I build for you?")
        if ok and req.strip():
            self._tool("forge", {"request": req.strip()}, True)

    def _ask_forge_update(self) -> None:
        app = self.app_pick.currentText()
        if not app:
            return
        req, ok = QInputDialog.getText(self, "The Forge", f"What should change in {app}?")
        if ok and req.strip():
            self._tool("forge", {"action": "update", "app": app, "request": req.strip()}, True)

    def _open_forge_folder(self) -> None:
        import os
        from pathlib import Path
        folder = Path(getattr(self, "_forge_folder", "") or ".")
        folder.mkdir(parents=True, exist_ok=True)
        try:
            if os.name == "nt":
                os.startfile(str(folder))   # noqa
            else:
                import webbrowser
                webbrowser.open(folder.resolve().as_uri())
        except Exception:
            pass

    def _approve(self) -> None:
        pid = self.prop_pick.currentData()
        if pid:
            self._tool("evolution", {"action": "apply", "proposal": pid}, True)   # shows the CONFIRM banner

    def _discard(self) -> None:
        pid = self.prop_pick.currentData()
        if pid:
            self._tool("evolution", {"action": "discard", "proposal": pid})

    def _rollback(self) -> None:
        if QMessageBox.question(self, "Roll back", "Undo the most recent update or improvement?") == \
                QMessageBox.StandardButton.Yes:
            self._tool("evolution", {"action": "rollback"}, True)

    def _add_lectures(self) -> None:
        d = QFileDialog.getExistingDirectory(self, "Your lecture folder")
        if d:
            self._tool("lectures", {"action": "add", "path": d}, True)

    def _clear_store(self) -> None:
        from core.command_center import ROOT
        name, rel = self.store_pick.currentText(), self.store_pick.currentData()
        if not rel or not str(rel).startswith("memory/"):
            return
        if QMessageBox.question(self, "Clear data", f"Delete all {name}? This can't be undone.") != \
                QMessageBox.StandardButton.Yes:
            return
        shutil.rmtree(ROOT / rel, ignore_errors=True)
        try:                                   # in-memory copies forget too
            if rel == "memory/sentinel":
                from core import sentinel
                sentinel._topics.clear()
            elif rel == "memory/study":
                from core.study import recall, library
                recall._cards = None
                library._lib = None
        except Exception:
            pass
        self.refresh()
