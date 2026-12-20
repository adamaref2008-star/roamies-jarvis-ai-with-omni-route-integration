"""
plugins/_uia.py — real clicks and keys in any Windows app, aimed by name.

Ported from OpenUltron (src/ultron/server/desktop_control.py, Apache-2.0,
https://github.com/codeWithNitish01/OpenUltron). Windows UI Automation — the
accessibility tree screen readers use — gives every button's name and on-screen
rectangle, so Pilot can click "Equals" instead of guessing pixels from a
screenshot. Changes from the original:

  * the mouse GLIDES to its target (the visible "AI cursor"), so you can see
    what it is about to press and grab the mouse to stop it;
  * the last position we put the cursor at is remembered, so Pilot can tell
    the user's hand from its own;
  * imports are lazy and guarded: on macOS / Linux, or without the
    `uiautomation` package, `available()` is False and nothing here runs.

Leading underscore: the plugin loader skips this file; plugins/pilot.py uses it.
"""
from __future__ import annotations

import platform
import re
import time
from typing import Any, NamedTuple

IS_WIN = platform.system() == "Windows"

RISKY = re.compile(
    r"\b(delete|remove|erase|format|uninstall|install|send|post|publish|submit|buy|pay|purchase|order|"
    r"transfer|empty recycle|reset|sign out|log ?out|shut ?down|restart|turn off|allow|grant|accept|agree)\b",
    re.I,
)
RISKY_KEYS = {"alt+f4", "ctrl+w", "ctrl+shift+w", "shift+delete", "delete",
              "ctrl+shift+delete", "ctrl+alt+delete", "win+l"}
SECRET_FIELD = re.compile(r"pass(word|code)|\bpin\b|otp|cvv|card number|security code", re.I)
CARD_LIKE = re.compile(r"\b(?:\d[ -]?){13,19}\b")

_VK = {"ctrl": 0x11, "control": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B,
       "enter": 0x0D, "return": 0x0D, "esc": 0x1B, "escape": 0x1B, "tab": 0x09,
       "space": 0x20, "backspace": 0x08, "delete": 0x2E, "del": 0x2E, "up": 0x26,
       "down": 0x28, "left": 0x25, "right": 0x27, "pageup": 0x21, "pagedown": 0x22,
       "home": 0x24, "end": 0x23, "insert": 0x2D, "printscreen": 0x2C}
_VK.update({f"f{i}": 0x6F + i for i in range(1, 13)})

last_cursor: tuple[int, int] | None = None     # where WE last put the mouse


def available() -> tuple[bool, str]:
    if not IS_WIN:
        return False, "Pilot's accessibility mode needs Windows"
    try:
        import uiautomation  # noqa: F401
    except Exception:
        return False, "the 'uiautomation' package is not installed (pip install uiautomation)"
    return True, ""


def _u32():
    import ctypes
    return ctypes.windll.user32


# ── real input ───────────────────────────────────────────────────────────────
def cursor_pos() -> tuple[int, int]:
    import ctypes
    import ctypes.wintypes as w
    pt = w.POINT()
    _u32().GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def key_down(vk: int) -> bool:
    return bool(_u32().GetAsyncKeyState(vk) & 0x8000)


def focus(hwnd: int) -> bool:
    """Bring a window to the foreground (attach-thread-input trick)."""
    import ctypes
    u, k = _u32(), ctypes.windll.kernel32
    if u.IsIconic(hwnd):
        u.ShowWindow(hwnd, 9)
    fg = u.GetForegroundWindow()
    if fg == hwnd:
        return True
    me = k.GetCurrentThreadId()
    threads = {u.GetWindowThreadProcessId(fg, None), u.GetWindowThreadProcessId(hwnd, None)} - {me}
    for t in threads:
        u.AttachThreadInput(me, t, True)
    try:
        u.BringWindowToTop(hwnd)
        u.SetForegroundWindow(hwnd)
        u.SetFocus(hwnd)
    finally:
        for t in threads:
            u.AttachThreadInput(me, t, False)
    time.sleep(0.15)
    if u.GetForegroundWindow() != hwnd:
        u.keybd_event(0x12, 0, 0, 0)
        u.keybd_event(0x12, 0, 2, 0)
        u.SetForegroundWindow(hwnd)
        time.sleep(0.15)
    return u.GetForegroundWindow() == hwnd


def press(combo: str) -> None:
    u = _u32()
    vks = []
    for k in [k.strip().lower() for k in combo.split("+") if k.strip()]:
        if k in _VK:
            vks.append(_VK[k])
        elif len(k) == 1 and k.isalnum():
            vks.append(ord(k.upper()))
        else:
            raise ValueError(f"Unknown key: {k}")
    for vk in vks:
        u.keybd_event(vk, 0, 0, 0)
    for vk in reversed(vks):
        u.keybd_event(vk, 0, 2, 0)


def glide(x: int, y: int, seconds: float = 0.28) -> None:
    """Move the real cursor smoothly to (x, y) — the visible AI cursor."""
    global last_cursor
    u = _u32()
    sx, sy = cursor_pos()
    steps = max(6, int(seconds * 90))
    for i in range(1, steps + 1):
        t = i / steps
        e = t * t * (3 - 2 * t)                  # smoothstep
        u.SetCursorPos(int(sx + (x - sx) * e), int(sy + (y - sy) * e))
        time.sleep(seconds / steps)
    last_cursor = (int(x), int(y))


def click_at(x: int, y: int, double: bool = False, right: bool = False) -> None:
    u = _u32()
    down, up = (0x0008, 0x0010) if right else (0x0002, 0x0004)
    glide(x, y)
    time.sleep(0.05)
    for _ in range(2 if double else 1):
        u.mouse_event(down, 0, 0, 0, 0)
        u.mouse_event(up, 0, 0, 0, 0)
        time.sleep(0.05)


def type_text(text: str) -> None:
    """Unicode typing with real key events (no clipboard)."""
    import ctypes
    import ctypes.wintypes as w

    class KEYBDINPUT(ctypes.Structure):
        _fields_ = [("wVk", w.WORD), ("wScan", w.WORD), ("dwFlags", w.DWORD),
                    ("time", w.DWORD), ("dwExtraInfo", ctypes.POINTER(w.ULONG))]

    class _U(ctypes.Union):
        _fields_ = [("ki", KEYBDINPUT), ("pad", ctypes.c_byte * 32)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", w.DWORD), ("u", _U)]

    u = _u32()
    for ch in text:
        if ch == "\n":
            press("enter")
            continue
        for flags in (0x0004, 0x0004 | 0x0002):
            inp = INPUT(type=1, u=_U(ki=KEYBDINPUT(0, ord(ch), flags, 0, None)))
            u.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
        time.sleep(0.006)


# ── finding windows and controls ─────────────────────────────────────────────
_ALIAS = {"edge": "msedge", "microsoft edge": "msedge", "file explorer": "explorer",
          "settings": "systemsettings", "vs code": "code", "vscode": "code",
          "calculator": "calculatorapp", "terminal": "windowsterminal"}
_HWNDS: dict[str, int] = {}


def windows() -> list[tuple[int, str, str]]:
    """(hwnd, title, exe) for every visible titled top-level window."""
    import ctypes
    import ctypes.wintypes as w
    import psutil
    u = _u32()
    out: list[tuple[int, str, str]] = []
    exes: dict[int, str] = {}

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(hwnd, _lp):
        n = u.GetWindowTextLengthW(hwnd)
        if not n or not u.IsWindowVisible(hwnd):
            return True
        buf = ctypes.create_unicode_buffer(n + 1)
        u.GetWindowTextW(hwnd, buf, n + 1)
        pid = w.DWORD()
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value not in exes:
            try:
                exes[pid.value] = psutil.Process(pid.value).name().lower().removesuffix(".exe")
            except Exception:
                exes[pid.value] = ""
        out.append((int(hwnd), buf.value, exes[pid.value]))
        return True

    u.EnumWindows(each, 0)
    return out


def find_hwnd(app: str) -> int | None:
    want = (app or "").lower().strip().removesuffix(".exe")
    if not want or want in ("active", "current", "this"):
        return int(_u32().GetForegroundWindow())
    alias = _ALIAS.get(want, want)
    cached = _HWNDS.get(want)
    u = _u32()
    if cached and u.IsWindow(cached) and u.IsWindowVisible(cached):
        return cached
    fg = u.GetForegroundWindow()
    best = None
    for hwnd, title, exe in windows():
        if exe == alias or (alias and alias in exe) or want in title.lower():
            if best is None or hwnd == fg:
                best = hwnd
    if best:
        _HWNDS[want] = best
    return best


class El(NamedTuple):
    name: str
    type: str
    x: int
    y: int
    password: bool


_CLICKABLE = {"ButtonControl", "HyperlinkControl", "MenuItemControl", "TabItemControl",
              "ListItemControl", "CheckBoxControl", "RadioButtonControl", "TreeItemControl",
              "SplitButtonControl", "EditControl", "ComboBoxControl", "DocumentControl"}
_CACHE: dict[int, tuple[float, list[El]]] = {}


def elements(hwnd: int, fresh: bool = False, limit: int = 400) -> list[El]:
    import uiautomation as auto
    now = time.monotonic()
    hit = _CACHE.get(hwnd)
    if hit and not fresh and now - hit[0] < 15:
        return hit[1]
    els: list[El] = []
    with auto.UIAutomationInitializerInThread():
        win = auto.ControlFromHandle(hwnd)
        if win is None:
            return []
        for ctrl, _d in auto.WalkControl(win, maxDepth=25):
            try:
                if ctrl.ControlTypeName not in _CLICKABLE or not ctrl.Name:
                    continue
                r = ctrl.BoundingRectangle
                if r.right <= r.left or r.bottom <= r.top or ctrl.IsOffscreen:
                    continue
                kind = ctrl.ControlTypeName.removesuffix("Control")
                els.append(El(ctrl.Name, kind, (r.left + r.right) // 2, (r.top + r.bottom) // 2,
                              kind == "Edit" and bool(getattr(ctrl, "IsPassword", False))))
                if len(els) >= limit:
                    break
            except Exception:
                continue
    _CACHE[hwnd] = (now, els)
    return els


def find(hwnd: int, name: str) -> El | None:
    want = (name or "").lower().strip()
    if not want:
        return None
    for fresh in (False, True):
        exact = partial = None
        for el in elements(hwnd, fresh=fresh):
            label = el.name.lower().strip()
            if label == want:
                exact = el
                break
            if partial is None and want in label:
                partial = el
        if exact or partial:
            return exact or partial
    return None


def focused_is_password() -> bool:
    try:
        import uiautomation as auto
        with auto.UIAutomationInitializerInThread():
            f = auto.GetFocusedControl()
            return bool(f is not None and getattr(f, "IsPassword", False))
    except Exception:
        return False


def title_of(hwnd: int) -> str:
    import ctypes
    u = _u32()
    n = u.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(n + 1)
    u.GetWindowTextW(hwnd, buf, n + 1)
    return buf.value


def window_info(hwnd: int) -> dict[str, Any]:
    return {"hwnd": hwnd, "title": title_of(hwnd)}
