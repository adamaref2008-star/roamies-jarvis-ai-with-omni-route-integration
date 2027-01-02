"""core/suit_picture.py — gets the picture of a suit from wherever it is: an address, a Google Images link, the clipboard.

A link to a picture is often a link to a page with the picture on it. Google's links carry the real address inside them;
other pages name their main picture in their head. Addresses are checked the way core/tasks/web.py checks them, so a page
can't point this at the user's own network.
"""
from __future__ import annotations

import base64
import io
import re
from urllib.parse import parse_qs, unquote_to_bytes, urljoin, urlparse

from PIL import Image

_MOST = 25_000_000
_LINK = re.compile(r"(?:https?://|data:image/)[^\s\"'<>]+", re.I)


def link(text: str) -> str:
    """The first address in a text, or nothing."""
    m = _LINK.search(text or "")
    return m.group(0) if m else ""


def _inside(url: str) -> str:
    """The address of the picture that a Google Images link carries."""
    parts = urlparse(url)
    if re.search(r"(^|\.)google\.[a-z.]+$", parts.hostname or ""):
        asked = parse_qs(parts.query)
        for key in ("imgurl", "url", "q"):
            got = (asked.get(key) or [""])[0]
            if got.startswith("http"):
                return got
    return ""


def _open(data: bytes) -> Image.Image | None:
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
        return img
    except Exception:
        return None


def _main_picture(page: str, base: str) -> list[str]:
    """Pictures a page says it is about, best first."""
    found = []
    for tag in re.findall(r"<(?:meta|link)\b[^>]*>", page, re.I):
        if re.search(r"(og:image|twitter:image|image_src)(?!:(?:width|height|alt|type))", tag, re.I):
            m = re.search(r"(?:content|href)\s*=\s*[\"']([^\"']+)", tag, re.I)
            if m:
                found.append(m.group(1))
    found += re.findall(r"<img\b[^>]*?\bsrc\s*=\s*[\"']([^\"']+\.(?:png|jpe?g|webp|avif)[^\"']*)", page, re.I)[:4]
    return list(dict.fromkeys(urljoin(base, f.replace("&amp;", "&")) for f in found))


def fetch(url: str, deep: int = 2) -> Image.Image:
    """The picture at an address, or on the page there. Raises ValueError with something to tell the user."""
    import requests
    from core.tasks.web import _UA, Refused, check_url
    if url.lower().startswith("data:image/"):
        head, _, body = url.partition(",")
        img = _open(base64.b64decode(body) if ";base64" in head else unquote_to_bytes(body))
        if img is None:
            raise ValueError("That copied picture is broken. Copy the image itself instead.")
        return img
    url = _inside(url) or url
    try:
        for _ in range(7):
            with requests.get(check_url(url), headers={"User-Agent": _UA, "Accept": "image/*,text/html;q=0.8,*/*;q=0.5"}, timeout=20, allow_redirects=False, stream=True) as r:
                if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("Location"):
                    url = urljoin(url, r.headers["Location"])
                    url = _inside(url) or url
                    continue
                if r.status_code >= 400:
                    raise ValueError(f"That site wouldn't hand over the picture ({r.status_code}). Right-click it, choose Copy image, and paste that instead.")
                data = b""
                for part in r.iter_content(65536):
                    data += part
                    if len(data) > _MOST:
                        raise ValueError("That file is too big for a picture.")
                kind = r.headers.get("Content-Type", "").lower()
            break
        else:
            raise ValueError("That link goes round in circles.")
    except Refused as e:
        raise ValueError(f"I can't open that link: {e}.") from None
    except requests.RequestException:
        raise ValueError("I couldn't reach that link. Copy the image itself and paste that instead.") from None
    img = _open(data)
    if img is not None:
        return img
    if "html" in kind and deep > 0:
        for more in _main_picture(data.decode("utf-8", "replace"), url)[:4]:
            try:
                got = fetch(more, deep - 1)
                if min(got.size) >= 90:
                    return got
            except ValueError:
                continue
    raise ValueError("There is no picture I can read at that link. Right-click the picture, choose Copy image, and paste that instead.")


def clipboard() -> Image.Image | None:
    """A copied image, a copied picture file, or the picture behind a copied address."""
    try:
        from PIL import ImageGrab
        got = ImageGrab.grabclipboard()
        if isinstance(got, list):                     # files copied in Explorer
            got = next((g for g in (_open(open(f, "rb").read()) for f in got[:3]) if g), None)
        if isinstance(got, Image.Image):
            return got
    except Exception:                                 # some systems have no picture clipboard
        pass
    try:
        import pyperclip
        where = link(pyperclip.paste())
    except Exception:
        where = ""
    return fetch(where) if where else None


def ready(img: Image.Image) -> Image.Image:
    """Turned upright, on a plain backdrop, and a size that can be measured: a search thumbnail is enlarged first."""
    from PIL import ImageOps
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "PA") or img.mode == "P" and "transparency" in img.info:
        img = img.convert("RGBA")                     # a cut-out would turn black when saved
        solid = img.getchannel("A").point(lambda a: 255 if a > 24 else 0).getbbox()
        if solid:                                     # most of a cut-out is often nothing
            room = max(img.size) // 25
            img = img.crop((max(0, solid[0] - room), max(0, solid[1] - room), min(img.width, solid[2] + room), min(img.height, solid[3] + room)))
        back = Image.new("RGBA", img.size, "#8a8f98")
        back.alpha_composite(img)
        img = back
    img = img.convert("RGB")
    img.thumbnail((1400, 1400))
    if max(img.size) < 900:
        k = min(4, 900 / max(img.size))
        img = img.resize((round(img.width * k), round(img.height * k)), Image.Resampling.LANCZOS)
    return img
