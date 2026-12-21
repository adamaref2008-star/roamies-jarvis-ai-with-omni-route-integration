"""
core/hive_notify.py — push notifications to your phone.

iPhone home-screen web apps can only receive push with a trusted HTTPS
certificate, which a PC at home doesn't have. So pushes go through ntfy
(free app: ntfy.sh, App Store and Play Store): Ultron makes a long random,
private channel name, you subscribe to it once in the ntfy app (scan the QR in
the Hive page), and every notification arrives as a real push.

What is sent: a short title and one or two lines — never files, screenshots
or your data. Messages pass through ntfy's server (or your own, if you set
"server" — ntfy is open source and self-hostable).

Sent for: missions finished or failed, approvals waiting (only when you're
away from the PC, unless you choose "always"), and alerts from Phoenix.
"""
from __future__ import annotations

import json
import secrets
import threading
import urllib.request


def cfg() -> dict:
    try:
        from memory.config_manager import load_api_keys
        return load_api_keys().get("hive") or {}
    except Exception:
        return {}


def enabled() -> bool:
    return bool(cfg().get("ntfy_topic"))


def setup(server: str = "") -> dict:
    """Make (or keep) the private channel. Returns {"topic","server","url"}."""
    from memory.config_manager import update_config
    c = dict(cfg())
    if not c.get("ntfy_topic"):
        c["ntfy_topic"] = "ultron-" + secrets.token_urlsafe(18).replace("-", "").replace("_", "")[:24]
    c["ntfy_server"] = (server or c.get("ntfy_server") or "https://ntfy.sh").rstrip("/")
    c.setdefault("approvals", "away")
    update_config(hive=c)
    return {"topic": c["ntfy_topic"], "server": c["ntfy_server"],
            "url": f"{c['ntfy_server']}/{c['ntfy_topic']}"}


def send(title: str, text: str, priority: str = "default", click: str = "") -> bool:
    c = cfg()
    if not c.get("ntfy_topic"):
        return False
    url = f"{(c.get('ntfy_server') or 'https://ntfy.sh').rstrip('/')}/{c['ntfy_topic']}"
    headers = {"Title": title.encode("utf-8", "replace").decode("latin-1", "replace")[:120],
               "Priority": priority if priority in ("min", "low", "default", "high", "urgent") else "default",
               "Tags": "robot"}
    if click or c.get("hive_url"):
        headers["Click"] = click or c["hive_url"]

    def go():
        try:
            req = urllib.request.Request(url, data=text[:400].encode("utf-8"), headers=headers, method="POST")
            urllib.request.urlopen(req, timeout=10).read()
        except Exception as e:
            print(f"[Hive] push failed: {e}")
    threading.Thread(target=go, daemon=True).start()
    return True


def approval(title: str, detail: str) -> bool:
    """An approval is waiting: push it when the owner is away (or always, if chosen)."""
    c = cfg()
    if not c.get("ntfy_topic"):
        return False
    mode = c.get("approvals", "away")
    if mode == "off":
        return False
    if mode == "away":
        try:
            from core import sentinel
            if float(sentinel.state().get("idle", 0)) < 180:
                return False                # they're at the PC: the banner is enough
        except Exception:
            pass
    return send("Ultron needs your approval", f"{title} — {detail}"[:300] + "\nApprove or decline in the Hive app.", "high")
