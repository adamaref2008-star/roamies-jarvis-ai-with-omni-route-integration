"""gui/roamies_host.py — Roamies, inside JARVIS.

Roamies (github.com/KenKaiii/Roamies, AGPL-3.0) is a Tauri app: a Rust shell, a
Node "sidecar" brain and a web page that draws the companion. This file is the
shell, rewritten in Qt, and JARVIS / Ultron is the brain:

  * the Roamies web layer (roamies/desktop.html + roamies/roamies/*.js, unchanged
    upstream files plus roamies/roamies/jarvis-bridge.js) runs in a transparent,
    always-on-top QWebEngineView over the screen the cursor is on;
  * the page's calls to Tauri (`window.__TAURI__.core.invoke`) are answered here
    through QWebChannel: click-through (set_hot), keyboard focus (set_typing),
    Esc watching, click watching for walkthroughs (ink_wait), and messages to
    the brain (sidecar_send);
  * the shell's calls INTO the page are the same as Tauri's: __roamiePtr (cursor),
    __roamieHost (the brain's events), __roamieSafe (screen edges and origin),
    __roamieClick, __roamieMoved.

So the companion follows your cursor, says JARVIS's / Ultron's replies in its
bubble, opens its ask bar beside the cursor (Ctrl+Shift+Space), and draws —
rings, frames, pointers, cards, charts, timelines, flowcharts, quizzes, 3-D
models — with Roamies' own renderer. No second program runs.

Qt thread only. Needs PyQt6-WebEngine; without it MainWindow keeps the simple
built-in buddy (gui/roamie.py) and the Qt annotation overlay (gui/annotate.py).
"""
from __future__ import annotations

import json
import platform
import time
from pathlib import Path

from PyQt6.QtCore import QFile, QIODevice, QObject, QPoint, QTimer, QUrl, Qt, pyqtSignal, pyqtSlot
from PyQt6.QtGui import QColor, QCursor
from PyQt6.QtWidgets import QApplication

_OS = platform.system()
ROOT = Path(__file__).resolve().parent.parent / "roamies"
LOOKS = ("custom", "classic", "jarvis", "glayos", "ultren", "anime", "sarah", "adrian", "rita",
         "nova", "friday", "duo", "spidey", "comet", "crystal",
         "lotus", "atom", "jelly", "ember", "frost", "bolt", "nebula", "cube", "moth", "gear", "planet", "prism", "pulse", "vortex", "lantern", "shuriken", "koi", "halo", "pixel", "owl", "cat", "zigzag", "robot", "ghost", "axolotl", "octopus", "sunflower", "mushroom", "ufo", "rocket", "dragonfly", "hourglass", "cloud", "cactus", "penguin")


def available() -> bool:
    try:
        from PyQt6.QtWebChannel import QWebChannel  # noqa: F401
        from PyQt6.QtWebEngineWidgets import QWebEngineView  # noqa: F401
    except Exception:
        return False
    return (ROOT / "desktop.html").is_file()


_SHIM = r"""
(() => {
  if (window.__TAURI__) return;
  // Only the sidekick (the companion that is the assistant), exactly as the Roamies app's shell sets it
  // (src-tauri/src/main.rs). Without this every demo creature the page knows wanders the desktop too.
  window.ROAMIE_ONLY = ['sidekick']; window.ROAMIE_AUTOSOUND = true; window.ROAMIE_UNIT = 400;
  let bridge = null; const queue = [];
  const call = (cmd, args, resolve) => bridge.invoke(cmd, JSON.stringify(args || {}), (r) => {
    try { resolve(r ? JSON.parse(r) : null); } catch (e) { resolve(null); } });
  window.__TAURI__ = { core: { invoke: (cmd, args) => new Promise((resolve) => {
    if (bridge) call(cmd, args, resolve); else queue.push([cmd, args, resolve]); }) } };
  const start = () => new QWebChannel(qt.webChannelTransport, (ch) => {
    bridge = ch.objects.roamiesHost;
    for (const [c, a, r] of queue.splice(0)) call(c, a, r);
  });
  if (window.qt && window.qt.webChannelTransport) start();
  else document.addEventListener('DOMContentLoaded', start);
})();
"""


class _Bridge(QObject):
    """The object the page sees as `roamiesHost`."""
    message = pyqtSignal(dict)            # sidecar_send → the brain (MainWindow)

    def __init__(self, host):
        super().__init__()
        self.host = host

    @pyqtSlot(str, str, result=str)
    def invoke(self, cmd: str, args: str) -> str:
        try:
            a = json.loads(args or "{}")
        except Exception:
            a = {}
        h = self.host
        try:
            if cmd == "set_hot":
                h.set_hot(bool(a.get("hot")))
            elif cmd == "set_typing":
                h.set_typing(bool(a.get("on")))
            elif cmd == "esc_watch":
                h.esc_on = bool(a.get("on"))
            elif cmd == "ink_wait":
                h.click_watch = bool(a.get("on"))
            elif cmd == "sidecar_send":
                msg = a.get("msg")
                if isinstance(msg, str):
                    try:
                        msg = json.loads(msg)
                    except Exception:
                        msg = {"type": "text", "text": msg}
                if isinstance(msg, dict):
                    self.message.emit(msg)
            elif cmd == "buddy":
                return "false"            # no native cursor buddy: the page draws it
            elif cmd == "set_hit_rects":
                pass
        except Exception as e:
            print(f"[Roamies] {cmd}: {e}")
        return "true"


class RoamiesHost(QObject):
    """Owns the overlay window. MainWindow talks to it; it talks to the page."""
    message = pyqtSignal(dict)            # from the page, for the brain

    def __init__(self, parent=None):
        super().__init__(parent)
        from PyQt6.QtWebChannel import QWebChannel
        from PyQt6.QtWebEngineCore import QWebEngineScript, QWebEngineSettings
        from PyQt6.QtWebEngineWidgets import QWebEngineView

        from PyQt6.QtWebEngineCore import QWebEnginePage

        class _Page(QWebEnginePage):
            def javaScriptConsoleMessage(self, level, msg, line, src):   # noqa: N802
                if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
                    print(f"[Roamies js] {msg} ({Path(src).name}:{line})")

        v = QWebEngineView()
        v.setPage(_Page(v))
        v.setWindowFlags(Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint)
        v.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        v.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        v.setStyleSheet("background: transparent;")
        v.page().setBackgroundColor(QColor(0, 0, 0, 0))
        st = v.settings()
        st.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        st.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)
        st.setAttribute(QWebEngineSettings.WebAttribute.ShowScrollBars, False)
        self.view = v

        self.bridge = _Bridge(self)
        self.bridge.message.connect(self._from_page)
        self.channel = QWebChannel(v.page())
        self.channel.registerObject("roamiesHost", self.bridge)
        v.page().setWebChannel(self.channel)

        scripts = v.page().scripts()
        f = QFile(":/qtwebchannel/qwebchannel.js")
        if f.open(QIODevice.OpenModeFlag.ReadOnly):
            qwc = bytes(f.readAll()).decode("utf-8")
            f.close()
        else:
            qwc = ""
        for name, src in (("qwebchannel", qwc), ("tauri-shim", _SHIM)):
            s = QWebEngineScript()
            s.setName(name)
            s.setSourceCode(src)
            s.setInjectionPoint(QWebEngineScript.InjectionPoint.DocumentCreation)
            s.setWorldId(QWebEngineScript.ScriptWorldId.MainWorld)
            s.setRunsOnSubFrames(False)
            scripts.insert(s)

        self.ready = False
        self.hot = None
        self.typing = False
        self.esc_on = False
        self.click_watch = False
        self.look = "jarvis"
        self.tint = ""                   # the speech bubble's colour, per assistant
        self.extras: dict = {}           # outfit, aura and size
        self.follow = False              # it sits in the corner unless asked to follow the mouse
        self._screen = None
        self._last_ptr = None
        self._keys = {"esc": False, "lb": False, "ask": False}
        self._esc_t = 0.0
        self._pending: list[dict] = []
        self._pending_js: list[str] = []
        self._pin_until = 0.0
        self._pin_screen = None
        self.linger = 20.0
        self._tmr = QTimer(self)
        self._tmr.timeout.connect(self._tick)
        v.loadFinished.connect(self._loaded)

    # ── lifecycle ────────────────────────────────────────────────────────────
    def start(self):
        self._place(force=True)
        # Load the page once; after that, showing Roamies again is instant
        # (it used to reload, which cost seconds before anything could draw).
        if not getattr(self, "_loaded_once", False):
            self._loaded_once = True
            self.view.setUrl(QUrl.fromLocalFile(str(ROOT / "desktop.html")))
        self.view.show()
        self.set_hot(False)
        self._tmr.start(16)

    def stop(self):
        self._tmr.stop()
        self.view.hide()

    def visible(self) -> bool:
        return self.view.isVisible()

    def _loaded(self, ok: bool):
        if not ok:
            print("[Roamies] the page did not load")
            return
        self._safe()

    # ── into the page ────────────────────────────────────────────────────────
    def js(self, code: str):
        try:
            self.view.page().runJavaScript(code)
        except Exception:
            pass

    def host(self, msg: dict):
        """One message from the brain, exactly as the sidecar would send it."""
        if not self.ready and msg.get("kind") not in ("look", "sound"):
            self._pending.append(msg)
            return
        self.js(f"window.__roamieHost && window.__roamieHost({json.dumps(msg)})")

    def set_look(self, look: str):
        self.look = look if look in LOOKS else "jarvis"
        self.js(f"window.__roamieHost && window.__roamieHost({json.dumps({'kind': 'look', 'look': self.look})})")

    def set_tint(self, colour: str):
        self.tint = colour or ""
        self._when_ready(f"window.Roamie && Roamie.setTint && Roamie.setTint({json.dumps(self.tint)})")

    def set_extras(self, extras: dict):
        self.extras.update(extras or {})
        self._when_ready(f"window.Roamie && Roamie.extras && Roamie.extras.set({json.dumps(self.extras)})")
        if "size" in self.extras:
            self.host({"kind": "size", "size": self.extras["size"]})

    def trick(self, name: str):
        self._when_ready(f"window.Roamie && Roamie.extras && Roamie.extras.trick({json.dumps(str(name))})")

    def timer(self, minutes: float):
        self._when_ready(f"window.Roamie && Roamie.extras && Roamie.extras.timer({float(minutes)})")

    def set_picture(self, data_url: str):
        """The user's own picture, ready for the "custom" design."""
        self._when_ready(f"window.Roamie && Roamie.ownPicture && Roamie.ownPicture({json.dumps(data_url)})")

    def set_follow(self, on: bool):
        self.follow = bool(on)
        if self.ready:
            self._apply_follow()

    def _apply_follow(self):
        self.host({"kind": "avatar_pin", "release": True} if self.follow
                  else {"kind": "avatar_pin", "corner": "bottom-right", "margin": 24})

    def say_reply(self, text: str):
        """A finished reply from the assistant, as one streamed turn."""
        text = " ".join(str(text or "").split())
        if not text:
            return
        self._when_ready("window.Roamie && (Roamie.quickClose = false)")   # time to read it
        self.host({"kind": "agent", "e": {"type": "start"}})
        self.host({"kind": "agent", "e": {"type": "text", "text": text}})
        self.host({"kind": "agent", "e": {"type": "done", "speech": text}})

    def caption(self, kind: str, text: str):
        """One step of a reply being spoken: start, the next words, or done."""
        if kind == "start":
            self._when_ready("window.Roamie && (Roamie.quickClose = true)")   # read along: close soon after
            self.host({"kind": "agent", "e": {"type": "start"}})
        elif kind == "text":
            self.host({"kind": "agent", "e": {"type": "text", "text": text}})
        elif kind == "done":
            self.host({"kind": "agent", "e": {"type": "done", "speech": text}})

    def heard(self, text: str):
        """What the user said, shown under the cursor before the answer."""
        self.host({"kind": "voice", "type": "state", "state": "listening"})
        self.host({"kind": "voice", "type": "final", "text": text})
        self.host({"kind": "voice", "type": "state", "state": "idle"})

    def summon(self, show: bool | None = None):
        self.host({"kind": "summon", **({"show": True} if show else {})})

    def open_ask(self, name: str = "JARVIS"):
        self.host({"kind": "ask", "id": f"jarvis-ask-{int(time.time() * 1000)}", "bar": True,
                   "prompt": f"Ask {name}…"})

    def _when_ready(self, code: str):
        if self.ready:
            self.js(code)
        else:
            self._pending_js.append(code)        # sent the moment the page says ui_ready

    def thinking(self):
        """Show the Roamie thinking beside the cursor the moment a drawing is asked
        for, so it never looks ignored while the model works out what to draw."""
        self._thinking = True
        self.host({"kind": "agent", "e": {"type": "start"}})
        QTimer.singleShot(45000, self._stop_thinking)   # never left thinking for good

    def _stop_thinking(self):
        if getattr(self, "_thinking", False):
            self._thinking = False
            self.host({"kind": "agent", "e": {"type": "done"}})

    def draw(self, spec: dict):
        self._stop_thinking()
        self._when_ready(f"window.__jarvisDraw && window.__jarvisDraw({json.dumps(spec)})")

    def clear(self):
        self._when_ready("window.__jarvisClear && window.__jarvisClear()")

    def to_page(self, gx: float, gy: float) -> tuple[float, float]:
        g = self.view.geometry()
        return gx - g.x(), gy - g.y()

    # ── from the page ────────────────────────────────────────────────────────
    def _from_page(self, msg: dict):
        if msg.get("type") in ("draw_done", "ink_cleared"):
            # the drawing is over: let the companion follow the cursor again (a little later,
            # so the last marks can be read where they are)
            QTimer.singleShot(int(self.linger * 1000), self._maybe_unpin)
        if msg.get("type") == "ui_ready":
            self.ready = True
            self.set_look(self.look)
            self.js(f"window.Roamie && Roamie.setTint && Roamie.setTint({json.dumps(self.tint)})")
            self.host({"kind": "sound", "on": True})
            # Replies keep their text in the bubble beside the cursor (JARVIS also speaks them).
            self.host({"kind": "keep_replies", "on": False})
            for m in self._pending:
                self.host(m)
            self._pending.clear()
            QTimer.singleShot(900, lambda: self.set_extras({}))
            QTimer.singleShot(600, self._apply_follow)      # once the companion exists
            for code in self._pending_js:
                self.js(code)
            self._pending_js.clear()
        self.message.emit(msg)

    # ── the window ───────────────────────────────────────────────────────────
    def set_hot(self, hot: bool):
        """Clicks land on the companion (hot) or go through to the app below."""
        hot = bool(hot) or self.typing
        if hot == self.hot:
            return
        self.hot = hot
        v = self.view
        if _OS == "Windows":
            try:
                import ctypes
                hwnd = int(v.winId())
                GWL_EXSTYLE, WS_EX_TRANSPARENT, WS_EX_LAYERED, WS_EX_NOACTIVATE = -20, 0x20, 0x80000, 0x08000000
                u = ctypes.windll.user32
                get = getattr(u, "GetWindowLongPtrW", u.GetWindowLongW)
                set_ = getattr(u, "SetWindowLongPtrW", u.SetWindowLongW)
                ex = get(hwnd, GWL_EXSTYLE) | WS_EX_LAYERED
                ex = (ex & ~WS_EX_TRANSPARENT) if hot else (ex | WS_EX_TRANSPARENT)
                ex = (ex & ~WS_EX_NOACTIVATE) if self.typing else (ex | WS_EX_NOACTIVATE)
                set_(hwnd, GWL_EXSTYLE, ex)
                return
            except Exception as e:
                print(f"[Roamies] click-through: {e}")
        v.setWindowFlag(Qt.WindowType.WindowTransparentForInput, not hot)
        if not v.isVisible():
            v.show()
        else:
            v.show()

    def set_typing(self, on: bool):
        self.typing = bool(on)
        self.hot = None
        self.set_hot(on)
        if on:
            self.view.activateWindow()
            self.view.raise_()
            self.view.setFocus()

    def pin_to(self, scr, seconds: float = 240.0):
        """Hold the overlay on one monitor while a drawing for that monitor plays,
        wherever the cursor wanders (multi-monitor explanations)."""
        self._pin_until = time.time() + max(5.0, seconds)
        self._pin_screen = scr
        self._place(force=True, scr=scr)

    def _maybe_unpin(self):
        if self._pin_until and time.time() < self._pin_until:
            self.unpin()

    def unpin(self):
        self._pin_until = 0.0
        self._pin_screen = None

    def _place(self, force: bool = False, scr=None):
        if scr is None and getattr(self, "_pin_until", 0.0) > time.time() and self._pin_screen is not None:
            scr = self._pin_screen
        scr = scr or QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        if scr is self._screen and not force:
            return
        moved = self._screen is not None
        self._screen = scr
        self.view.setGeometry(scr.geometry())
        if moved:
            self.js("window.__roamieMoved && window.__roamieMoved()")
        self._safe()

    def _safe(self):
        scr = self._screen or QApplication.primaryScreen()
        g, a = scr.geometry(), scr.availableGeometry()
        safe = {"top": a.top() - g.top(), "left": a.left() - g.left(),
                "right": g.right() - a.right(), "bottom": g.bottom() - a.bottom(),
                "ox": g.x(), "oy": g.y()}
        self.js(f"window.__roamieSafe && window.__roamieSafe({json.dumps(safe)})")

    # ── per frame: the cursor, and the keys a click-through window cannot hear ─
    def _keys_down(self):
        if _OS != "Windows":
            return None
        try:
            import ctypes
            k = ctypes.windll.user32.GetAsyncKeyState
            down = lambda vk: bool(k(vk) & 0x8000)  # noqa: E731
            return {"esc": down(0x1B), "lb": down(0x01),
                    "ask": down(0x11) and down(0x10) and down(0x20)}
        except Exception:
            return None

    ask_requested = pyqtSignal()

    def _tick(self):
        self._place()
        p = QCursor.pos()
        g = self.view.geometry()
        x, y = p.x() - g.x(), p.y() - g.y()
        if (x, y) != self._last_ptr:
            self._last_ptr = (x, y)
            self.js(f"window.__roamiePtr && window.__roamiePtr({x},{y},{time.time() * 1000:.0f})")
        keys = self._keys_down()
        if keys is not None:
            if keys["esc"] and not self._keys["esc"] and self.esc_on:
                self.host({"kind": "esc"})
            if keys["lb"] and not self._keys["lb"] and self.click_watch:
                self.js(f"window.__roamieClick && window.__roamieClick({x},{y})")
            if keys["ask"] and not self._keys["ask"]:
                self.ask_requested.emit()
            self._keys = keys
