"""core/custom_picture.py — a Roamie made from the user's own picture.

The picture is copied into config/, which updates leave alone and which is never published.
"""
from __future__ import annotations

import base64
import re
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "config" / "roamie_custom"
SIDE = 384


def path_for(who: str) -> Path:
    return FOLDER / f"{re.sub(r'[^a-z0-9]', '', who.lower()) or 'jarvis'}.png"


def data_url(who: str) -> str:
    p = path_for(who)
    return "data:image/png;base64," + base64.b64encode(p.read_bytes()).decode() if p.is_file() else ""


def save(source: str, who: str) -> Path:
    """Square it, shrink it, and clear a plain white backdrop if it has one."""
    from PIL import Image, ImageDraw
    with Image.open(source) as opened:
        img = opened.convert("RGBA")
    img.thumbnail((SIDE, SIDE))
    w, h = img.size
    for corner in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        r, g, b, a = img.getpixel(corner)
        if a > 200 and min(r, g, b) > 235:          # only what touches the edge is removed
            ImageDraw.floodfill(img, corner, (255, 255, 255, 0), thresh=30)
    box = img.getchannel("A").getbbox()
    if box:
        img = img.crop(box)
    side = max(img.size)
    square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    square.paste(img, ((side - img.width) // 2, (side - img.height) // 2))
    FOLDER.mkdir(parents=True, exist_ok=True)
    square.save(path_for(who))
    return path_for(who)
