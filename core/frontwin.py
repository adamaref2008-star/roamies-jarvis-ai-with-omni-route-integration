"""
core/frontwin.py — "the thing the user is looking at", not the assistant itself.

When the user talks to JARVIS / Ultron or presses one of its buttons, the
assistant's own window is the one in front. Every tool that works on "the
screen" (explaining it, drawing on it, piloting it, sharing it) must work on
the window behind that — the app or browser the user was actually using.

  frontmost_other()      the top visible window that is not ours (Windows)
  bring_forward(hwnd)    put it in front, reliably (the attach-thread trick)
  focus_user_window()    both, in one call: True if the front window changed
  exclude_from_capture(hwnd)
                         Windows 10 2004+: screenshots and screen recordings
                         (and so the live share) see what is BEHIND this
                         window, never the window itself — the assistant does
                         not end up describing its own interface.

All Windows-only and silent elsewhere (False / None): the callers have a
portable fallback (minimising the main window).
"""
from __future__ import annotations

import os
import platform
import time

IS_WIN = platform.system() == "Windows"
_OWN = os.getpid()


def _u32():
    import ctypes
    return ctypes.windll.user32


def _pid_of(hwnd: int) -> int:
    import ctypes
    import ctypes.wintypes as w
    pid = w.DWORD()
    _u32().GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value)


def _is_ours(hwnd: int) -> bool:
    pid = _pid_of(hwnd)
    if pid == _OWN:
        return True
    try:                                    # the terminal / launcher we run under
        import psutil
        parent = psutil.Process(_OWN).parent()
        while parent is not None:
            if parent.pid == pid:
                return True
            parent = parent.parent()
    except Exception:
        pass
    return False


def frontmost_other() -> int | None:
    """Top-most ordinary window that is not the assistant's (Windows)."""
    if not IS_WIN:
        return None
    try:
        import ctypes
        u = _u32()
        GW_HWNDNEXT, GWL_EXSTYLE, WS_EX_TOOLWINDOW, GW_OWNER = 2, -20, 0x80, 4
        h = u.GetTopWindow(0)
        seen = 0
        while h and seen < 600:
            seen += 1
            if (u.IsWindowVisible(h) and not u.IsIconic(h) and u.GetWindowTextLengthW(h) > 0
                    and not (u.GetWindowLongW(h, GWL_EXSTYLE) & WS_EX_TOOLWINDOW)
                    and not u.GetWindow(h, GW_OWNER) and not _is_ours(h)):
                buf = ctypes.create_unicode_buffer(256)
                u.GetClassNameW(h, buf, 256)
                if buf.value not in ("Progman", "WorkerW", "Shell_TrayWnd", "Windows.UI.Core.CoreWindow"):
                    return int(h)
            h = u.GetWindow(h, GW_HWNDNEXT)
    except Exception:
        pass
    return None


def bring_forward(hwnd: int) -> bool:
    if not IS_WIN or not hwnd:
        return False
    try:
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
        finally:
            for t in threads:
                u.AttachThreadInput(me, t, False)
        time.sleep(0.12)
        if u.GetForegroundWindow() != hwnd:
            u.keybd_event(0x12, 0, 0, 0)        # the Alt-tap unlock
            u.keybd_event(0x12, 0, 2, 0)
            u.SetForegroundWindow(hwnd)
            time.sleep(0.12)
        return u.GetForegroundWindow() == hwnd
    except Exception:
        return False


def ours_in_front() -> bool:
    if not IS_WIN:
        return False
    try:
        return _is_ours(_u32().GetForegroundWindow())
    except Exception:
        return False


def focus_user_window() -> bool:
    """If the assistant is in front, bring the user's own window forward."""
    if not ours_in_front():
        return False
    h = frontmost_other()
    return bool(h) and bring_forward(h)


def exclude_from_capture(hwnd: int) -> bool:
    """Keep this window out of screenshots and screen recordings (Win10 2004+)."""
    if not IS_WIN or not hwnd:
        return False
    try:
        WDA_EXCLUDEFROMCAPTURE = 0x11
        return bool(_u32().SetWindowDisplayAffinity(int(hwnd), WDA_EXCLUDEFROMCAPTURE))
    except Exception:
        return False
