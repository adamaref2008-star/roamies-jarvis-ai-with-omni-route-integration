"""
core/pilot_cursor.py — while the AI has the mouse, the mouse looks like it.

Pilot (and autopilot) turn the real Windows cursor blue for JARVIS and red for
Ultron, so it is obvious at a glance that the AI is driving. gui/pilot_aura.py
adds the glow that follows it. The user's own cursor scheme is ALWAYS put back:
when piloting ends, when the app exits, and at the next start if the app ever
died while piloting (a marker file remembers that the cursor was changed).

How: a 32×32 cursor (.cur) is drawn in the colour, loaded with
LoadCursorFromFileW and installed for the arrow, hand and I-beam with
SetSystemCursor; SystemParametersInfo(SPI_SETCURSORS) restores the user's set.
Windows only; elsewhere every call is a quiet no-op (the aura still shows).
"""
from __future__ import annotations

import atexit
import os
import platform
import struct
import tempfile
from pathlib import Path

IS_WIN = platform.system() == "Windows"
_MARK = Path(tempfile.gettempdir()) / "jarvis_pilot_cursor.on"
_active = False

# OCR_NORMAL, OCR_HAND, OCR_IBEAM, OCR_APPSTARTING
_IDS = (32512, 32649, 32513, 32650)

# the classic arrow, on a 32×32 grid (tip at 0,0)
_ARROW = [(1, 1), (1, 23), (6, 18), (10, 27), (14, 25.5), (10, 16.5), (17, 16.5)]


def make_cursor_file(color: str, path: Path) -> Path:
    """Write a 32×32 32-bit .cur: the arrow in `color`, a dark rim, a soft glow."""
    from PIL import Image, ImageDraw, ImageFilter
    col = color.lstrip("#")
    rgb = tuple(int(col[i:i + 2], 16) for i in (0, 2, 4))
    size = 32
    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(glow).polygon(_ARROW, fill=rgb + (200,))
    glow = glow.filter(ImageFilter.GaussianBlur(1.6))
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    img.alpha_composite(glow)
    d = ImageDraw.Draw(img)
    d.polygon(_ARROW, fill=rgb + (255,), outline=(10, 12, 18, 255))
    # a white glint down the left edge so it reads on dark backgrounds
    d.line([(2.5, 4), (2.5, 19)], fill=(255, 255, 255, 170), width=1)

    px = img.tobytes("raw", "BGRA")
    rows = [px[r * size * 4:(r + 1) * size * 4] for r in range(size)]
    xor = b"".join(reversed(rows))                    # bottom-up
    and_mask = b"\x00" * (4 * size)                   # 1 bpp, 32 px → 4 bytes a row
    bih = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, len(xor) + len(and_mask), 0, 0, 0, 0)
    image = bih + xor + and_mask
    header = struct.pack("<HHH", 0, 2, 1)             # reserved, type 2 = cursor, one image
    entry = struct.pack("<BBBBHHII", size, size, 0, 0, 1, 1, len(image), 6 + 16)   # hotspot (1, 1)
    path.write_bytes(header + entry + image)
    return path


def colour(color: str) -> bool:
    """Show the AI's cursor. True if the system cursor was changed."""
    global _active
    if not IS_WIN:
        return False
    try:
        import ctypes
        u = ctypes.windll.user32
        u.LoadCursorFromFileW.restype = ctypes.c_void_p
        path = make_cursor_file(color, Path(tempfile.gettempdir()) / f"jarvis_pilot_{color.lstrip('#')}.cur")
        ok = False
        for oid in _IDS:
            h = u.LoadCursorFromFileW(str(path))      # SetSystemCursor takes ownership: one per id
            if h:
                ok = bool(u.SetSystemCursor(ctypes.c_void_p(h), oid)) or ok
        if ok:
            _active = True
            _MARK.write_text(str(os.getpid()))
        return ok
    except Exception as e:
        print(f"[PilotCursor] {e}")
        return False


def restore() -> None:
    """Put the user's own cursor scheme back (safe to call any time)."""
    global _active
    if not IS_WIN:
        return
    try:
        import ctypes
        SPI_SETCURSORS = 0x57
        ctypes.windll.user32.SystemParametersInfoW(SPI_SETCURSORS, 0, None, 0)
    except Exception as e:
        print(f"[PilotCursor] restore: {e}")
    _active = False
    try:
        _MARK.unlink()
    except Exception:
        pass


def recover_after_crash() -> None:
    """At start-up: if a previous run died while piloting, the cursor is still
    coloured — put it back."""
    if _MARK.exists():
        restore()


atexit.register(lambda: _active and restore())
