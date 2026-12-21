"""
core/gameinput.py — keyboard and mouse the way games read them (Windows).

Most games ignore ordinary "virtual key" input for movement and read the
keyboard's hardware SCAN CODES, and they turn the camera from RELATIVE mouse
movement, not from where the cursor is. So this sends exactly that through
Windows SendInput, can hold several keys and a mouse button at once, and keeps
track of what is held so everything can always be released.

Only keys a game needs are allowed: no Windows key, no Alt, no Delete, no
function keys that close things. Nothing here hides that it is software; it is
the same input call accessibility tools and macro keyboards use.
"""
from __future__ import annotations

import platform
import time

# US physical positions (scan code set 1): WASD is in the same place on any layout
SCAN = {
    "esc": 0x01, "1": 0x02, "2": 0x03, "3": 0x04, "4": 0x05, "5": 0x06, "6": 0x07, "7": 0x08, "8": 0x09,
    "9": 0x0A, "0": 0x0B, "backspace": 0x0E, "tab": 0x0F, "q": 0x10, "w": 0x11, "e": 0x12, "r": 0x13,
    "t": 0x14, "y": 0x15, "u": 0x16, "i": 0x17, "o": 0x18, "p": 0x19, "enter": 0x1C, "ctrl": 0x1D,
    "a": 0x1E, "s": 0x1F, "d": 0x20, "f": 0x21, "g": 0x22, "h": 0x23, "j": 0x24, "k": 0x25, "l": 0x26,
    "shift": 0x2A, "z": 0x2C, "x": 0x2D, "c": 0x2E, "v": 0x2F, "b": 0x30, "n": 0x31, "m": 0x32,
    "space": 0x39, "f5": 0x3F, "up": 0x48, "left": 0x4B, "right": 0x4D, "down": 0x50,
}
_EXTENDED = {"up", "left", "right", "down"}
_ALIASES = {"spacebar": "space", "jump": "space", "lshift": "shift", "control": "ctrl", "lctrl": "ctrl",
            "escape": "esc", "return": "enter", "arrowup": "up", "arrowdown": "down",
            "arrowleft": "left", "arrowright": "right"}
_BUTTONS = {"left": (0x0002, 0x0004), "right": (0x0008, 0x0010), "middle": (0x0020, 0x0040)}
STOP_KEY_VK = 0x7B          # F12

held_keys: set[str] = set()
held_buttons: set[str] = set()


def key_name(name: str) -> str:
    n = str(name or "").strip().lower()
    n = _ALIASES.get(n, n)
    return n if n in SCAN else ""


def available() -> tuple[bool, str]:
    if platform.system() != "Windows":
        return False, "game control needs Windows"
    return True, ""


def _send(kind: str, a: int = 0, b: int = 0, c: int = 0) -> None:
    """kind 'key': a=scan, b=flags. kind 'mouse': a=dx, b=dy, c=(flags, data) packed by the callers."""
    import ctypes
    from ctypes import wintypes

    class KI(ctypes.Structure):
        _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", wintypes.DWORD),
                    ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class MI(ctypes.Structure):
        _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", wintypes.DWORD),
                    ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD), ("dwExtraInfo", ctypes.c_size_t)]

    class U(ctypes.Union):
        _fields_ = [("ki", KI), ("mi", MI)]

    class INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("u", U)]

    if kind == "key":
        one = INPUT(type=1, u=U(ki=KI(wVk=0, wScan=a, dwFlags=b, time=0, dwExtraInfo=0)))
    else:
        flags, data = c >> 32, c & 0xFFFFFFFF
        one = INPUT(type=0, u=U(mi=MI(dx=a, dy=b, mouseData=data, dwFlags=flags, time=0, dwExtraInfo=0)))
    ctypes.windll.user32.SendInput(1, ctypes.byref(one), ctypes.sizeof(INPUT))


def _mouse(flags: int, dx: int = 0, dy: int = 0, data: int = 0) -> None:
    _send("mouse", int(dx), int(dy), (flags << 32) | (data & 0xFFFFFFFF))


def key_down(name: str) -> bool:
    n = key_name(name)
    if not n:
        return False
    held_keys.add(n)
    _send("key", SCAN[n], 0x0008 | (0x0001 if n in _EXTENDED else 0))
    return True


def key_up(name: str) -> None:
    n = key_name(name)
    if n:
        _send("key", SCAN[n], 0x0008 | 0x0002 | (0x0001 if n in _EXTENDED else 0))
        held_keys.discard(n)


def button_down(button: str = "left") -> None:
    b = button if button in _BUTTONS else "left"
    held_buttons.add(b)
    _mouse(_BUTTONS[b][0])


def button_up(button: str = "left") -> None:
    b = button if button in _BUTTONS else "left"
    _mouse(_BUTTONS[b][1])
    held_buttons.discard(b)


def move_relative(dx: int, dy: int) -> None:
    _mouse(0x0001, dx, dy)


def move_to(x: int, y: int) -> None:
    """Absolute, for menus and inventories."""
    import ctypes
    ctypes.windll.user32.SetCursorPos(int(x), int(y))


def wheel(notches: int) -> None:
    _mouse(0x0800, data=int(notches) * 120)


def release_all() -> None:
    for k in list(held_keys):
        try:
            key_up(k)
        except Exception:
            held_keys.discard(k)
    for b in list(held_buttons):
        try:
            button_up(b)
        except Exception:
            held_buttons.discard(b)


def stop_pressed() -> bool:
    """F12, readable even while the game has the keyboard."""
    try:
        import ctypes
        return bool(ctypes.windll.user32.GetAsyncKeyState(STOP_KEY_VK) & 0x8000)
    except Exception:
        return False


def pause(seconds: float) -> None:
    time.sleep(seconds)
