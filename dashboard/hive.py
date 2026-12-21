"""
dashboard/hive.py — ULTRON HIVE: the phone side of Ultron, served by the PC.

    http://<PC>:8000/hive   → add it to the iPhone home screen (Share → Add to Home Screen)

Everything here sits behind the dashboard's own login: a one-time pairing key
from the PC (Remote Control), then a per-device token that survives restarts
and can be revoked from the PC. Endpoints:

    status       what Ultron is doing: systems, missions, approvals, PC load
    screen       the live PC screen as JPEG frames, with the AI's cursor state
    input        tap / type / key / scroll on the PC — taking control stops
                 any automation first (Navigator, Pilot)
    stop         emergency stop: everything automated stops at once
    approval     the CONFIRM waiting on the PC, answered from the phone
    vision       a photo from the phone camera → explained, or turned into
                 notes in your lecture library
    files        phone → PC (the existing upload) with what to do next;
                 PC → phone through Documents/Ultron Outbox
    missions     Delegate's queue: add, list, cancel
    notify       set up push notifications (ntfy)

AWAY FROM HOME: install Tailscale (free) on the PC and the phone; the Hive
then works at the PC's Tailscale address, encrypted end to end by Tailscale,
with no ports opened to the internet.
"""
from __future__ import annotations

import asyncio
import hashlib
import io
import json
import os
import secrets
import threading
import time
from pathlib import Path

try:                     # module level: FastAPI resolves the `req: Request` hints from here
    from fastapi import Request
except Exception:        # the dashboard's packages aren't installed; install() isn't called then
    Request = None

BASE = Path(__file__).resolve().parent.parent
DEVICES = BASE / "config" / "hive_devices.json"
STATIC = Path(__file__).parent / "static"


def outbox() -> Path:
    docs = Path.home() / "Documents"
    p = (docs if docs.is_dir() else Path.home()) / "Ultron Outbox"
    p.mkdir(parents=True, exist_ok=True)
    return p


def h(tok: str) -> str:
    return hashlib.sha256(tok.encode()).hexdigest()


# ── paired devices, remembered across restarts ──────────────────────────────
def load_devices() -> dict:
    try:
        return json.loads(DEVICES.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_devices(devs: dict) -> None:
    try:
        DEVICES.parent.mkdir(parents=True, exist_ok=True)
        DEVICES.write_text(json.dumps(devs, indent=1), encoding="utf-8")
    except Exception as e:
        print(f"[Hive] couldn't save devices: {e}")


def tailscale_ip() -> str:
    """The PC's Tailscale address (100.64.0.0/10), if Tailscale is running."""
    try:
        import psutil
        for addrs in psutil.net_if_addrs().values():
            for a in addrs:
                ip = getattr(a, "address", "")
                if ip.startswith("100.") and 64 <= int(ip.split(".")[1]) <= 127:
                    return ip
    except Exception:
        pass
    return ""


# ── the PC side of each action (plain functions: testable without a server) ──
def status() -> dict:
    out = {"t": time.time()}
    try:
        from core import command_center as cc
        snap = cc.snapshot()
        ov = snap.get("overview", {})
        out.update(persona=ov.get("persona", "JARVIS"), systems=ov.get("systems", []),
                   active=ov.get("active", []), alerts=ov.get("alerts", []), now=ov.get("now", ""),
                   activity=ov.get("activity", [])[-12:], pc=snap.get("pc", {}),
                   council=snap.get("council", {}))
    except Exception as e:
        out["error"] = str(e)
    try:
        import psutil
        out["load"] = {"cpu": psutil.cpu_percent(interval=None), "ram": psutil.virtual_memory().percent}
    except Exception:
        pass
    try:
        from core import confirm
        out["approval"] = {"title": confirm.pending_title(), "detail": confirm.pending_detail()} \
            if confirm.pending_title() else None
    except Exception:
        out["approval"] = None
    try:
        from core import delegate
        out["missions"] = [dict(m, describe=delegate.describe(m)) for m in delegate.missions()[-15:]]
    except Exception:
        out["missions"] = []
    try:
        from core import game_pilot
        g = game_pilot.status()
        out["game"] = {k: g.get(k) for k in ("watching", "watch_game", "watch_state", "playing", "game", "goal", "step", "last")}
    except Exception:
        out["game"] = None
    try:
        from core import navigator
        from plugins import pilot
        out["ai_driving"] = bool(navigator.running() or pilot._state.get("running"))
        out["ai_goal"] = (navigator._S.get("goal") if navigator.running() else pilot._state.get("goal", "")) or ""
        out["ai_last"] = (navigator._S.get("last") if navigator.running() else pilot._state.get("last", "")) or ""
    except Exception:
        out["ai_driving"] = False
    return out


def stop_all() -> str:
    done = []
    for name, fn in (("Navigator", lambda: __import__("core.navigator", fromlist=["x"]).stop()),
                     ("Pilot", lambda: __import__("plugins.pilot", fromlist=["x"]).run({"action": "stop"})),
                     ("Council", lambda: __import__("core.council", fromlist=["x"]).cancel()),
                     ("Forge", lambda: __import__("core.forge", fromlist=["x"]).cancel()),
                     ("Engineer", lambda: __import__("core.evolution.engineer", fromlist=["x"]).cancel())):
        try:
            fn()
            done.append(name)
        except Exception:
            pass
    try:
        from core.study import examiner
        if examiner.active():
            examiner.stop()
    except Exception:
        pass
    return "Stopped: " + ", ".join(done)


def answer_approval(accept: bool, title: str) -> str:
    from core import confirm
    cur = confirm.pending_title()
    if not cur:
        return "Nothing is waiting for approval."
    if title and title != cur:
        return "That approval changed; refresh and look again."    # never approve something unseen
    confirm.resolve(bool(accept))
    return ("Approved: " if accept else "Declined: ") + cur


def screen_jpeg(width: int = 960, quality: int = 60, monitor: int = 1) -> bytes:
    import mss
    from PIL import Image, ImageDraw
    with mss.mss() as sct:
        mons = sct.monitors
        mon = mons[monitor] if 0 < monitor < len(mons) else mons[1]
        raw = sct.grab(mon)
        img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
    try:
        import pyautogui
        cx, cy = pyautogui.position()
        cx, cy = cx - mon["left"], cy - mon["top"]
        if 0 <= cx < img.width and 0 <= cy < img.height:
            d = ImageDraw.Draw(img)
            r = max(6, img.width // 160)
            d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=(255, 60, 60), width=3)
    except Exception:
        pass
    if img.width > width:
        img = img.resize((width, int(img.height * width / img.width)))
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def send_input(d: dict, monitor: int = 1) -> str:
    """The owner acts on the PC from the phone. Any automation stops first."""
    import pyautogui
    pyautogui.FAILSAFE = False
    act = str(d.get("action") or "")
    try:
        from core import navigator
        from plugins import pilot
        if navigator.running() or pilot._state.get("running"):
            stop_all()
    except Exception:
        pass
    if act in ("tap", "double", "right", "move"):
        import mss
        with mss.mss() as sct:
            mons = sct.monitors
            mon = mons[monitor] if 0 < monitor < len(mons) else mons[1]
        x = mon["left"] + int(max(0.0, min(1.0, float(d.get("x", 0)))) * mon["width"])
        y = mon["top"] + int(max(0.0, min(1.0, float(d.get("y", 0)))) * mon["height"])
        if act == "move":
            pyautogui.moveTo(x, y)
        else:
            pyautogui.click(x, y, clicks=2 if act == "double" else 1, button="right" if act == "right" else "left")
        return "ok"
    if act == "type":
        pyautogui.write(str(d.get("text", ""))[:2000], interval=0.01)
        return "ok"
    if act == "key":
        keys = [k.strip().lower() for k in str(d.get("key", "")).split("+") if k.strip()][:4]
        if keys:
            pyautogui.hotkey(*keys)
        return "ok"
    if act == "scroll":
        pyautogui.scroll(int(float(d.get("dy", 0)) * -5))
        return "ok"
    return "unknown action"


def lock_pc() -> str:
    try:
        import ctypes
        ctypes.windll.user32.LockWorkStation()
        return "Locked."
    except Exception as e:
        return f"Couldn't lock: {e}"


_VISION = {
    "explain": ("Explain what is in this photo for a medical/university student: identify what it shows "
                "(a diagram, a structure, a slide, an error message…), explain it clearly, and point out "
                "the 3 most important things to remember. {q}"),
    "notes": ("Turn this photo (lecture slide, whiteboard or handwritten notes) into clean, well-structured "
              "study notes in Markdown: a title, headings, bullet points, every term and number exactly as "
              "written. Don't add facts that aren't in the photo. {q}"),
    "ask": "{q}",
    "error": ("This is a photo of an error message or screen. Read it exactly, say what went wrong in plain "
              "words, and give the fix step by step. {q}"),
}


def vision(image: bytes, mime: str, mode: str = "explain", question: str = "") -> dict:
    from core import gemini
    from google.genai import types
    prompt = _VISION.get(mode, _VISION["explain"]).format(q=question or "")
    resp = gemini.call([types.Part.from_bytes(data=image, mime_type=mime or "image/jpeg"), prompt],
                       tier=gemini.SMART, timeout_ms=90_000, vision=True)
    text = (getattr(resp, "text", None) or "").strip() if resp is not None else ""
    if not text:
        return {"ok": False, "text": "I couldn't read the photo this time."}
    out = {"ok": True, "text": text}
    if mode == "notes":
        try:
            from datetime import datetime
            folder = Path.home() / "Documents" / "Ultron Notes"
            folder.mkdir(parents=True, exist_ok=True)
            first = text.strip().splitlines()[0].lstrip("# ").strip()[:50] or "Notes"
            safe = "".join(c for c in first if c.isalnum() or c in " -_").strip() or "Notes"
            f = folder / f"{datetime.now().strftime('%Y-%m-%d %H%M')} {safe}.md"
            f.write_text(text, encoding="utf-8")
            from core.study import library
            library.add(str(f))
            out["saved"] = str(f)
        except Exception as e:
            out["saved_error"] = str(e)
    return out


def file_action(path: Path, action: str, player=None) -> str:
    if not path.exists():
        return "That file isn't on the PC any more."
    if action == "open":
        try:
            os.startfile(str(path))      # noqa
            return f"Opened {path.name} on the PC."
        except Exception as e:
            return f"Couldn't open it: {e}"
    if action in ("lectures", "quiz"):
        from core.study import library, recall
        r = library.add(str(path))
        if r.get("error") or (not r.get("added") and not r.get("skipped")):
            return f"Couldn't read {path.name}: {'; '.join(r.get('failed') or [r.get('error', '')])}"
        if action == "lectures":
            return f"{path.name} is in your lecture library."
        made = recall.make_cards(path.stem, "", 12)
        if made.get("error"):
            return made["error"]
        return f"Made {made['made']} flashcards from {path.name}. Say 'quiz me' on either device."
    return "Unknown action."


# ── routes ───────────────────────────────────────────────────────────────────
def install(app, server, auth, valid) -> None:
    from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response

    server._device_sessions.update(load_devices())

    def bearer(req) -> str:
        return req.headers.get("authorization", "").removeprefix("Bearer ").strip()

    def deny():
        return JSONResponse({"error": "Unauthorized"}, status_code=401)

    async def threaded(fn, *a):
        return await asyncio.get_running_loop().run_in_executor(None, lambda: fn(*a))

    @app.get("/hive", response_class=HTMLResponse)
    async def hive_page():
        return HTMLResponse((STATIC / "hive.html").read_text(encoding="utf-8"))

    @app.get("/hive/manifest.json")
    async def manifest():
        # No start_url on purpose: iOS then opens the home-screen app at the address the page
        # had when it was added, which carries the pairing over (Safari and home-screen
        # apps don't share storage).
        return JSONResponse({"name": "Ultron", "short_name": "Ultron", "display": "standalone",
                             "background_color": "#05070b", "theme_color": "#05070b",
                             "icons": [{"src": "/hive/icon.png", "sizes": "180x180", "type": "image/png"}]})

    @app.get("/hive/icon.png")
    async def icon():
        from PIL import Image, ImageDraw
        im = Image.new("RGB", (180, 180), (5, 7, 11))
        d = ImageDraw.Draw(im)
        d.ellipse((30, 30, 150, 150), outline=(255, 40, 60), width=8)
        d.ellipse((70, 70, 110, 110), fill=(255, 60, 70))
        buf = io.BytesIO()
        im.save(buf, "PNG")
        return Response(buf.getvalue(), media_type="image/png")

    @app.post("/api/hive/pair")
    async def pair(req: Request):
        """Pair this device with the one-time key shown on the PC (Remote Control)."""
        who = getattr(getattr(req, "client", None), "host", "") or "unknown"
        wait = server._throttle.blocked_for(who)
        if wait > 0:
            return JSONResponse({"ok": False, "error": f"Too many tries. Wait {int(wait) + 1} s."}, status_code=429)
        body = await req.json()
        pin = str(body.get("pin", "")).strip().upper()
        if pin not in server._pending_keys or server._pending_keys[pin] <= time.time():
            server._throttle.record_failure(who)
            return JSONResponse({"ok": False, "error": "That key is wrong or expired. Press Remote Control on the PC for a new one."},
                                status_code=401)
        server._throttle.clear(who)
        del server._pending_keys[pin]
        tok, dev = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        server._tokens[tok] = time.time()
        server._token_keys[tok] = pin
        name = str(body.get("name") or req.headers.get("user-agent", "phone"))[:80]
        server._device_sessions[h(dev)] = {"session_key": pin, "name": name, "added": time.time()}
        save_devices(server._device_sessions)
        asyncio.create_task(server.broadcast({"type": "sys", "text": f"Hive: a new device paired ({name[:40]})."}))
        return JSONResponse({"ok": True, "token": tok, "device_token": dev})

    @app.post("/api/hive/resume")
    async def resume(req: Request):
        """A paired device coming back (after the app or the PC restarted)."""
        body = await req.json()
        dev = str(body.get("device_token") or "")
        rec = server._device_sessions.get(h(dev)) if dev else None
        if not rec:
            return JSONResponse({"ok": False}, status_code=401)
        tok = secrets.token_urlsafe(32)
        server._tokens[tok] = time.time()
        server._token_keys[tok] = rec["session_key"]
        rec["last_seen"] = time.time()
        save_devices(server._device_sessions)
        return JSONResponse({"ok": True, "token": tok})

    @app.get("/api/hive/status")
    async def st(req: Request):
        if not auth(req):
            return deny()
        data = await threaded(status)
        data["tailscale"] = tailscale_ip()
        return JSONResponse(json.loads(json.dumps(data, default=str)))

    @app.get("/api/hive/screen")
    async def screen(token: str = "", w: int = 960, m: int = 1):
        if not valid(token):
            return Response(status_code=401)
        try:
            jpg = await threaded(screen_jpeg, max(320, min(1920, w)), 60, m)
            return Response(jpg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
        except Exception as e:
            return JSONResponse({"error": str(e)}, status_code=500)

    @app.post("/api/hive/input")
    async def inp(req: Request):
        if not auth(req):
            return deny()
        d = await req.json()
        try:
            return JSONResponse({"ok": True, "result": await threaded(send_input, d, int(d.get("monitor", 1)))})
        except Exception as e:
            return JSONResponse({"ok": False, "error": str(e)}, status_code=500)

    @app.post("/api/hive/stop")
    async def stop(req: Request):
        if not auth(req):
            return deny()
        return JSONResponse({"ok": True, "result": await threaded(stop_all)})

    @app.post("/api/hive/lock")
    async def lock(req: Request):
        if not auth(req):
            return deny()
        return JSONResponse({"ok": True, "result": await threaded(lock_pc)})

    @app.post("/api/hive/approve")
    async def approve(req: Request):
        if not auth(req):
            return deny()
        d = await req.json()
        return JSONResponse({"ok": True, "result": await threaded(answer_approval, bool(d.get("accept")),
                                                                  str(d.get("title") or ""))})

    @app.post("/api/hive/vision")
    async def vis(req: Request):
        if not auth(req):
            return deny()
        form = await req.form()
        f = form.get("image")
        if f is None:
            return JSONResponse({"ok": False, "text": "No photo."}, status_code=400)
        data = await f.read()
        if len(data) > 15_000_000:
            return JSONResponse({"ok": False, "text": "That photo is too large."}, status_code=413)
        res = await threaded(vision, data, getattr(f, "content_type", "image/jpeg"),
                             str(form.get("mode") or "explain"), str(form.get("question") or ""))
        return JSONResponse(res)

    @app.post("/api/hive/file-action")
    async def faction(req: Request):
        if not auth(req):
            return deny()
        d = await req.json()
        name = Path(str(d.get("name") or "")).name
        res = await threaded(file_action, server._uploads_dir / name, str(d.get("action") or ""))
        return JSONResponse({"ok": True, "result": res})

    @app.get("/api/hive/outbox")
    async def ob(req: Request):
        if not auth(req):
            return deny()
        files = sorted((p for p in outbox().iterdir() if p.is_file()), key=lambda p: -p.stat().st_mtime)[:50]
        return JSONResponse({"files": [{"name": p.name, "kb": round(p.stat().st_size / 1024)} for p in files]})

    @app.get("/api/hive/outbox/{name}")
    async def ob_get(name: str, token: str = ""):
        if not valid(token):
            return Response(status_code=401)
        p = outbox() / Path(name).name
        if not p.is_file():
            return Response(status_code=404)
        return FileResponse(str(p), filename=p.name)

    @app.get("/api/hive/missions")
    async def ms(req: Request):
        if not auth(req):
            return deny()
        from core import delegate
        return JSONResponse({"missions": [dict(m, describe=delegate.describe(m)) for m in delegate.missions()[-30:]]})

    @app.post("/api/hive/missions")
    async def ms_add(req: Request):
        if not auth(req):
            return deny()
        from core import delegate
        d = await req.json()
        if d.get("cancel"):
            return JSONResponse({"ok": True, "result": delegate.cancel(str(d["cancel"]))})
        text = str(d.get("text") or "").strip()
        if len(text) < 4:
            return JSONResponse({"ok": False, "error": "Say what to do."}, status_code=400)
        m = delegate.add(text, d.get("when") or {"type": "now"}, int(d.get("priority") or 2))
        return JSONResponse({"ok": True, "mission": delegate.describe(m)})

    @app.post("/api/hive/game")
    async def game(req: Request):
        if not auth(req):
            return deny()
        d = await req.json()
        from plugins import game_pilot
        params = {k: d[k] for k in ("action", "goal", "game", "minutes", "on") if k in d}
        res = await threaded(lambda: game_pilot.run(params, getattr(server, "_player", None)))
        return JSONResponse({"ok": True, "result": str(res)[:600]})

    @app.post("/api/hive/notify")
    async def notify_setup(req: Request):
        if not auth(req):
            return deny()
        from core import hive_notify
        info = hive_notify.setup()
        try:
            from memory.config_manager import update_config
            c = dict(hive_notify.cfg())
            ip = tailscale_ip() or server._ip
            c["hive_url"] = f"http://{ip}:8000/hive"
            update_config(hive=c)
        except Exception:
            pass
        hive_notify.send("Ultron is connected", "Notifications from your PC will arrive here.", "low")
        return JSONResponse({"ok": True, **info})
