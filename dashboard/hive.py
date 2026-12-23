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
        out["game"] = {k: g.get(k) for k in ("watching", "watch_game", "watch_state", "playing", "game", "goal",
                                             "step", "last", "status", "profiles")}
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


def _experiences() -> list[dict]:
    import holo
    return [{"name": c.name, "category": c.category} for c in holo.load()]


def holo_info(player) -> dict:
    """The Holo Lab's state and what it offers."""
    try:
        state = player.holo_status() if player else {"open": False}
        return {"status": state, "experiences": _experiences()}
    except Exception as e:
        return {"status": {"open": False}, "experiences": [], "error": str(e)}


def holo_control(player, action: str, value: str = "") -> str:
    """Open, close and adjust the Holo Lab. Only these fixed actions; "!" marks a refusal."""
    if player is None:
        return "!Ultron on the PC isn't ready yet."
    on_off = value if value in ("on", "off") else ""
    if action == "open":
        names = {e["name"].lower() for e in _experiences()}
        if value and value.lower() not in names:
            return "!There's no Holo Lab experience with that name."
        player.open_holo(value.lower())
        return f"Opening {value or 'the Holo Lab'} on your PC."
    if action == "close":
        player.open_holo("close")
        return "Closed the Holo Lab; the camera is released."
    if action in ("glow", "gestures") and on_off:
        if not player.holo_status().get("open"):
            return "!Open the Holo Lab first."
        player.open_holo(f"{action}:{on_off}")
        return f"Turned {action} {on_off}."
    return "!Unknown Holo Lab action."


def stop_all() -> str:
    done = []
    for name, fn in (("Navigator", lambda: __import__("core.navigator", fromlist=["x"]).stop()),
                     ("Pilot", lambda: __import__("plugins.pilot", fromlist=["x"]).run({"action": "stop"})),
                     ("Council", lambda: __import__("core.council", fromlist=["x"]).cancel()),
                     ("Forge", lambda: __import__("core.forge", fromlist=["x"]).cancel()),
                     ("Engineer", lambda: __import__("core.evolution.engineer", fromlist=["x"]).cancel()),
                     ("Game Pilot", lambda: __import__("core.game_loop", fromlist=["x"]).stop())):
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


# ── chat: text Ultron from the phone ────────────────────────────────────────
CHAT = BASE / "memory" / "hive_chat.json"
REPLY_WAIT = 30.0             # the voice session gets this long before the text brain answers
_chat_lock = threading.RLock()


def chat_history(after: int = 0) -> list[dict]:
    try:
        rows = json.loads(CHAT.read_text(encoding="utf-8"))
    except Exception:
        rows = []
    return [r for r in rows if r["id"] > after]


def chat_add(who: str, text: str) -> dict:
    with _chat_lock:
        rows = chat_history()
        row = {"id": (rows[-1]["id"] + 1) if rows else 1, "who": who, "text": str(text)[:4000], "t": time.time()}
        rows = (rows + [row])[-200:]
        try:
            CHAT.parent.mkdir(parents=True, exist_ok=True)
            CHAT.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        except Exception as e:
            print(f"[Hive] chat not saved: {e}")
        return row


def record(msg: dict) -> None:
    """Every conversation line the PC broadcasts, so the phone sees the same chat."""
    if msg.get("type") == "log" and msg.get("text"):
        who = "me" if msg.get("speaker") == "user" else "ultron"
        last = chat_history()[-1:] or [{}]
        if last[0].get("text") != msg["text"]:
            chat_add(who, msg["text"])


def direct_reply(text: str) -> str:
    """Answer by text, without the voice session (it's off, asleep or slow)."""
    from core import gemini
    talk = "\n".join(f"{'Owner' if r['who'] == 'me' else 'You'}: {r['text'][:600]}" for r in chat_history()[-14:])
    try:
        s = status()
        ctx = (f"Now on the PC: {s.get('now') or 'nothing noted'}. Persona: {s.get('persona', 'JARVIS')}.")
        name = s.get("persona", "JARVIS")
    except Exception:
        ctx, name = "", "JARVIS"
    prompt = (f"You are {name}, the owner's personal AI assistant, replying to a text from their phone. {ctx}\n"
              "Reply in plain text, helpfully and briefly, in character. You are in text-only mode right now: you "
              "can talk, explain and plan, but you cannot do things on the PC from this reply, so never claim "
              "you did. To get something done, tell them to use Missions or wait for the voice session.\n\n"
              f"Conversation:\n{talk}\nOwner: {text}\nYou:")
    return gemini.text(prompt, tier=gemini.FAST, timeout_ms=45_000) or \
        "I couldn't reach any AI model just now. Check the PC's internet and key, then try again."


def chat_send(text: str, server=None) -> dict:
    """The owner's message. Goes to the live assistant (which can act on the PC)
    when it's up; otherwise, or if it stays silent, the text brain answers."""
    mine = chat_add("me", text)

    def fallback():
        if not any(r["who"] == "ultron" for r in chat_history(mine["id"])):
            chat_add("ultron", direct_reply(text))
    ready = getattr(server, "_live_ready", None)
    if callable(ready) and ready():
        t = threading.Timer(REPLY_WAIT, fallback)
        t.daemon = True
        t.start()
        return {"id": mine["id"], "route": "live"}
    threading.Thread(target=fallback, daemon=True, name="hive-chat").start()
    return {"id": mine["id"], "route": "text"}


def alert_list() -> dict:
    from core import alerts, hive_notify
    return {"connected": hive_notify.enabled(),
            "alerts": [{"id": r["id"], "label": alerts.describe(r)} for r in alerts.everything()]}


def mini_identity() -> dict:
    """Who is on at the PC, for the phone's header: name, colour and Roamie picture."""
    import base64
    from pathlib import Path

    from core import custom_picture
    from memory.config_manager import get_assistant_name
    from plugins.persona import current_look, who
    me, look = who(), current_look()
    name = {"ultron": "Ultron", "nova": "EV", "friday": "Friday"}.get(me) or get_assistant_name() or "JARVIS"
    colour = {"ultron": "#ff3b3b", "nova": "#e45cff", "friday": "#ff9d2e"}.get(me, "#3fd0ff")
    picture = (custom_picture.path_for(me) if look == "custom" else
               Path(__file__).resolve().parent.parent / "assets" / "roamie_designs" / f"{look}.png")
    face = "data:image/png;base64," + base64.b64encode(picture.read_bytes()).decode() if picture.is_file() else ""
    return {"name": name, "color": colour, "face": face}


_MARKS = """You are drawing on a picture to explain it. The user asks: "{question}"
Reply with JSON only:
{{"say": "1-3 short sentences answering",
 "marks": [{{"box": [x, y, w, h], "kind": "box|circle|arrow|underline|highlight", "label": "max 6 words"}}]}}
Boxes are in 0-1000 units of the picture. 1 to 6 marks, in the order to look at them."""


def mini_annotate(data_url: str, question: str, ask=None) -> dict:
    """Marks for the phone to draw. No picture given means: the PC's screen right now."""
    import base64

    from core import gemini
    if data_url:
        jpeg = base64.b64decode(data_url.split(",", 1)[-1], validate=True)
        if len(jpeg) > 8_000_000:
            raise ValueError("That photo is too large.")
    else:
        jpeg = screen_jpeg(1400, 75)
    prompt = _MARKS.format(question=question.strip()[:300] or "Explain what is here.")
    if ask is None:
        from google.genai import types
        resp = gemini.call([types.Part.from_bytes(data=jpeg, mime_type="image/jpeg"), prompt],
                           tier=gemini.SMART, timeout_ms=45_000, vision=True)
        raw = getattr(resp, "text", "") or ""
    else:
        raw = ask(prompt)
    found = gemini.parse_json(raw, default=None)
    if not isinstance(found, dict):
        raise ValueError("I couldn't work out what to mark. Try asking again.")
    marks = []
    for m in (found.get("marks") or [])[:6]:
        try:
            box = [max(0.0, min(1000.0, float(v))) for v in m["box"]]
            if len(box) == 4:
                marks.append({"box": box, "kind": str(m.get("kind") or "box"), "label": str(m.get("label") or "")[:48]})
        except Exception:
            continue
    return {"say": str(found.get("say") or "")[:500], "marks": marks,
            "image": "data:image/jpeg;base64," + base64.b64encode(jpeg).decode()}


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

    @app.get("/hive/mini", response_class=HTMLResponse)
    async def mini_page():
        return HTMLResponse((STATIC / "mini.html").read_text(encoding="utf-8"))

    @app.get("/hive/cute.css")
    async def cute_css():
        return Response((STATIC / "cute.css").read_text(encoding="utf-8"), media_type="text/css")

    @app.get("/hive/cute.js")
    async def cute_js():
        return Response((STATIC / "cute.js").read_text(encoding="utf-8"), media_type="application/javascript")

    @app.post("/api/hive/annotate")
    async def annotate(req: Request):
        if not auth(req):
            return deny()
        d = await req.json()
        try:
            result = await threaded(mini_annotate, str(d.get("image") or ""), str(d.get("question") or ""))
        except Exception as e:
            return JSONResponse({"error": str(e)[:200]})
        return JSONResponse(result)

    @app.get("/api/hive/mini")
    async def mini_who(req: Request):
        if not auth(req):
            return deny()
        return JSONResponse(mini_identity())

    @app.get("/api/hive/alerts")
    async def alerts_get(req: Request):
        if not auth(req):
            return deny()
        return JSONResponse(alert_list())

    @app.post("/api/hive/alerts")
    async def alerts_post(req: Request):
        if not auth(req):
            return deny()
        from core import alerts
        d = await req.json()
        error = ""
        if d.get("delete"):
            alerts.delete(str(d["delete"]))
        else:
            try:
                alerts.add(d.get("kind"), d.get("value"), d.get("text"))
            except ValueError as e:
                error = str(e)
        return JSONResponse({**alert_list(), "error": error})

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
        ink = (44, 16, 36)
        im = Image.new("RGB", (180, 180), (28, 16, 40))
        d = ImageDraw.Draw(im)                                   # the phone app's little blob
        d.line((90, 46, 90, 24), fill=(255, 170, 205), width=6)
        d.ellipse((80, 12, 100, 32), fill=(255, 215, 120))
        d.ellipse((28, 40, 152, 158), fill=(255, 122, 165))
        for x in (64, 116):
            d.ellipse((x - 11, 80, x + 11, 108), fill=ink)
            d.ellipse((x - 3, 84, x + 6, 93), fill=(255, 255, 255))
        for x in (46, 134):
            d.ellipse((x - 10, 108, x + 10, 120), fill=(255, 84, 130))
        d.arc((74, 100, 106, 130), 20, 160, fill=ink, width=6)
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
        mode, question = str(form.get("mode") or "explain"), str(form.get("question") or "")
        chat_add("me", f"📷 {question or mode}")
        res = await threaded(vision, data, getattr(f, "content_type", "image/jpeg"), mode, question)
        chat_add("ultron", res.get("text", ""))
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

    @app.get("/api/hive/chat")
    async def chat_get(req: Request, after: int = 0):
        if not auth(req):
            return deny()
        return JSONResponse({"messages": chat_history(after)})

    @app.post("/api/hive/chat")
    async def chat_post(req: Request):
        if not auth(req):
            return deny()
        text = str((await req.json()).get("text") or "").strip()
        if not text:
            return JSONResponse({"ok": False}, status_code=400)
        res = chat_send(text, server)
        if res["route"] == "live":
            await server._command_queue.put(text)
            if server._wake_callback:
                server._wake_callback()
        return JSONResponse({"ok": True, **res})

    @app.get("/api/hive/holo")
    async def holo_get(req: Request):
        if not auth(req):
            return deny()
        return JSONResponse(holo_info(getattr(server, "_player", None)))

    @app.post("/api/hive/holo")
    async def holo_post(req: Request):
        if not auth(req):
            return deny()
        d = await req.json()
        result = holo_control(getattr(server, "_player", None), str(d.get("action") or ""),
                              str(d.get("value") or ""))
        return JSONResponse({"ok": not result.startswith("!"), "result": result.lstrip("!")})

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
            try:
                page = (await req.json()).get("page")
            except Exception:
                page = None
            c["hive_url"] = f"http://{ip}:8000/hive" + ("/mini" if page == "mini" else "")
            update_config(hive=c)
        except Exception:
            pass
        hive_notify.send("Ultron is connected", "Notifications from your PC will arrive here.", "low")
        return JSONResponse({"ok": True, **info})
