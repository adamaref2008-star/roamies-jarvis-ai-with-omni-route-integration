"""core/suitlink.py — the line between the assistants and the Skyforge armour in Minecraft.

While the link is on, we listen on this PC only and leave the port and a one-time key in a small
file in the user's home folder. The Suit Link mod reads it and connects to us. Messages are one
line of JSON each. Turning the link off deletes the file and hangs up; the game carries on.
"""
from __future__ import annotations

import atexit
import collections
import hmac
import json
import os
import queue
import random
import re
import secrets
import shutil
import socket
import threading
import time
import zipfile
from pathlib import Path

JAR = Path(__file__).resolve().parent.parent / "assets" / "minecraft" / "suitlink-1.0.0.jar"
FILE = Path.home() / ".suitlink" / "link.json"
PING = 4.0
INSIDE = "skyforge_ai.mixins.json"            # in a Skyforge that has all of this built in
_URGENT = ("power is getting low", "reserve", "too hot", "ice on", "failing", "hurt", "creeper", "breath", "surface", "lava", "back control")
_lock = threading.RLock()
_server: "_Server | None" = None
_ui = None
_greeted: dict = {}               # who said hello to the suit, and when
note = ""                         # what the panel says under the title


def _conf() -> dict:
    from memory.config_manager import get_plugin_config
    return get_plugin_config("suitlink")


def _save(values: dict) -> None:
    from memory.config_manager import save_plugin_config
    save_plugin_config("suitlink", values)


def speaks() -> bool:
    return _conf().get("speak", True) is not False


def set_speaks(value: bool) -> None:
    _save({"speak": bool(value)})


def _name() -> str:
    from core.banter import NAMES
    from plugins.persona import who
    return NAMES.get(who(), "JARVIS")


# ── on and off ──────────────────────────────────────────────────────────────
def attach(ui) -> None:
    """The app is ready. If the link was on when it last closed, wait for the game again."""
    global _ui
    _ui = ui
    try:
        if _conf().get("on"):
            connect(add_mod=False)
    except Exception as e:
        print(f"[Suit] not resumed: {e}")


def is_on() -> bool:
    return _server is not None


def linked() -> bool:
    s = _server
    return bool(s and s.client)


def state() -> dict:
    """The suit's last report, or {}."""
    s = _server
    return dict(s.state) if s and s.client else {}


def connect(add_mod: bool = True) -> str:
    """Start listening, and put the mod beside Skyforge if it isn't there. Can take a second."""
    global _server, note
    with _lock:
        if _server is None:
            _server = _Server()
            _save({"on": True})
        if linked():
            note = ""
            return "Already connected to the suit."
        note = "Waiting for Minecraft…"
    if add_mod:
        said = install()
        with _lock:
            if _server is not None and not linked():
                note = said
        return said
    return note


def disconnect() -> str:
    global _server, note
    with _lock:
        s, _server = _server, None
        note = ""
        _save({"on": False})
    if s is None:
        return "The suit wasn't connected."
    s.close()
    return "Suit disconnected."


@atexit.register
def _bye() -> None:
    if _server is not None:
        _server.close()


# ── putting the mod in place ────────────────────────────────────────────────
def mod_folders() -> list[Path]:
    """Every mods folder on this PC with Skyforge in it: launchers' usual places, and the running game."""
    home, roots = Path.home(), []
    data = Path(os.environ.get("APPDATA") or home / "AppData" / "Roaming")
    roots += [data / ".minecraft" / "mods", home / ".minecraft" / "mods",
              home / "Library" / "Application Support" / "minecraft" / "mods"]
    for base, pattern in ((home / "curseforge" / "minecraft" / "Instances", "*/mods"),
                          (data / "ModrinthApp" / "profiles", "*/mods"),
                          (data / "com.modrinth.theseus" / "profiles", "*/mods"),
                          (data / "PrismLauncher" / "instances", "*/*minecraft/mods"),
                          (data / ".minecraft" / "versions", "*/mods"),
                          (data / "ATLauncher" / "instances", "*/mods")):
        try:
            roots += sorted(base.glob(pattern))
        except OSError:
            pass
    try:
        import psutil
        for p in psutil.process_iter(["name", "cmdline"]):
            if "java" not in (p.info["name"] or "").lower():
                continue
            args = p.info["cmdline"] or []
            if "--gameDir" in args[:-1]:
                roots.append(Path(args[args.index("--gameDir") + 1]) / "mods")
    except Exception:
        pass
    picked = _conf().get("mods_folder")
    if picked:
        roots.append(Path(picked))
    out = []
    for r in roots:
        try:
            if r not in out and any(r.glob("skyforge-*.jar")):
                out.append(r)
        except OSError:
            pass
    return out


def _whole(jar: Path) -> bool:
    """Is this the Skyforge with the assistant already inside?"""
    try:
        with zipfile.ZipFile(jar) as z:
            return INSIDE in z.namelist()
    except (OSError, zipfile.BadZipFile):
        return False


def _downloaded() -> Path | None:
    """The newest full Skyforge in the user's Downloads, if they saved it there."""
    found = []
    for d in (Path.home() / "Downloads", Path.home() / "OneDrive" / "Downloads"):
        try:
            found += [f for f in d.glob("skyforge-*.jar") if _whole(f)]
        except OSError:
            pass
    return max(found, key=lambda f: (_version(f), f.stat().st_mtime), default=None)


def _version(jar: Path) -> tuple:
    """1.18.0 as numbers. The mod updates itself, so an older copy in Downloads must never win."""
    m = re.match(r"skyforge-(\d+(?:\.\d+)*)", jar.name)
    return tuple(int(n) for n in m.group(1).split(".")) if m else ()


def install(folder: str = "") -> str:
    """Get the mod in place next to the user's others. Says what happened, in words for the user."""
    if folder:
        if not any(Path(folder).glob("skyforge-*.jar")):
            return "Skyforge isn't in that folder. Pick the mods folder it is in."
        _save({"mods_folder": folder})
    folders = mod_folders()
    if not folders:
        return "I couldn't find Skyforge. Choose the mods folder it is in."
    fresh, added, swapped = _downloaded(), 0, False
    for f in folders:
        try:
            have = list(f.glob("skyforge-*.jar"))
            whole = [j for j in have if _whole(j)]
            if fresh and not any(_version(j) >= _version(fresh) for j in whole):
                part = f / (fresh.name + ".part")
                shutil.copyfile(fresh, part)
                try:
                    for j in have:                    # two Skyforges stop the game from starting; keep the old one aside
                        os.replace(j, j.with_name(j.name + ".old"))
                    os.replace(part, f / re.sub(r"\s*\(\d+\)", "", fresh.name))
                finally:
                    part.unlink(missing_ok=True)
                whole, swapped = [fresh], True
            if whole:
                for old in f.glob("suitlink-*.jar"):  # it is built in now, and two would both answer
                    old.unlink()
                continue
            new = f / JAR.name
            if new.exists() and new.stat().st_size == JAR.stat().st_size:
                continue
            for old in f.glob("suitlink-*.jar"):
                old.unlink()
            shutil.copyfile(JAR, new)
            added += 1
        except OSError:
            return "Windows wouldn't let me update the mod. Close Minecraft, then connect again."
    if swapped:
        return "The new Skyforge is in place. Start Minecraft (or restart it if it is open)."
    return ("Suit Link is now next to Skyforge. Start Minecraft (or restart it if it is open)." if added
            else "Waiting for Minecraft…")


def _game_started() -> float | None:
    """When the Minecraft that is open now was started, or None if it isn't open."""
    import psutil
    for p in psutil.process_iter(["name", "cmdline", "create_time"]):
        if "java" in (p.info["name"] or "").lower() and "--gameDir" in (p.info["cmdline"] or []):
            return p.info["create_time"]
    return None


def missing() -> str:
    """What is stopping the link right now, and what to do about it."""
    folders = mod_folders()
    if not folders:
        return "I can't find Skyforge. Press Choose mods folder and pick the one it is in."
    ready = [j for f in folders for j in f.glob("s*.jar") if j.name.startswith("suitlink-")
             or (j.name.startswith("skyforge-") and _whole(j))]
    began = _game_started()
    if not ready:
        return ("Close Minecraft, press Disconnect, then Connect, so I can add my half of the mod." if began else
                "Skyforge is there without my half of it. Press Disconnect, then Connect.")
    if began is None:
        return "Start Minecraft with your NeoForge profile. It connects by itself."
    if began < min(j.stat().st_ctime for j in ready):
        return "Minecraft was opened before the mod was added. Close it and start it again."
    return "Minecraft is open. If this stays, press M in the game and then Connect."


# ── the line itself ─────────────────────────────────────────────────────────
class _Server:
    def __init__(self):
        self.state: dict = {}
        self.client: socket.socket | None = None
        self.forge = False                            # can this game make new suits?
        self.printer = False                          # and print them from a picture?
        self.closed = threading.Event()
        self._send_lock = threading.Lock()
        self._next = 0
        self._waiting: dict[int, queue.Queue] = {}
        self._alerts: queue.Queue = queue.Queue(maxsize=4)
        self._spoke = self._contact = self.asked = self.quiet = 0.0
        self._key = secrets.token_hex(24)
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self._sock.bind(("127.0.0.1", 0))
        self._sock.listen(2)
        self._socks = [self._sock]
        try:                                          # NeoForge has Java call this PC by its IPv6 name; answer there too
            six = socket.socket(socket.AF_INET6, socket.SOCK_STREAM)
            try:
                six.setsockopt(socket.IPPROTO_IPV6, socket.IPV6_V6ONLY, 1)
                six.bind(("::1", self._sock.getsockname()[1]))
                six.listen(2)
                self._socks.append(six)
            except OSError:
                six.close()
        except OSError:
            pass                                      # no IPv6 on this PC, so the game won't use it either
        FILE.parent.mkdir(parents=True, exist_ok=True)
        part = FILE.with_suffix(".part")
        with open(os.open(part, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
            json.dump({"port": self._sock.getsockname()[1], "key": self._key}, f)
        os.replace(part, FILE)
        for work in (self._ping, self._speak, self._explain, self._company):
            threading.Thread(target=work, daemon=True, name=f"suit{work.__name__}").start()
        for s in self._socks:
            threading.Thread(target=self._accept, args=(s,), daemon=True, name="suit_accept").start()

    def _explain(self) -> None:
        """While nothing has connected, keep the panel's line true."""
        global note
        while not self.closed.wait(4):
            if self.client is None:
                try:
                    said = missing()
                except Exception as e:                # a folder or program vanished while we looked
                    print(f"[Suit] couldn't check the game: {e}")
                    continue
                if self.client is None and not self.closed.is_set():
                    note = said

    def close(self) -> None:
        if self.closed.is_set():
            return
        self.closed.set()
        try:                                          # another copy of the app may have its own by now
            if json.loads(FILE.read_text(encoding="utf-8")).get("key") == self._key:
                FILE.unlink()
        except (OSError, ValueError):
            pass
        for s in (*self._socks, self.client):
            self._hang_up(s)
        self.client = None

    @staticmethod
    def _hang_up(s) -> None:
        if s is None:
            return
        try:
            s.shutdown(socket.SHUT_RDWR)              # wakes a thread that is waiting on it
        except OSError:
            pass
        s.close()

    def send(self, message: dict) -> bool:
        s = self.client
        if s is None:
            return False
        try:
            with self._send_lock:
                s.sendall((json.dumps(message) + "\n").encode())
            return True
        except OSError:
            self._hang_up(s)
            return False

    def order(self, message: dict, wait: float = 4.0) -> str | None:
        """Send an order and wait for the suit's answer. None if there was none."""
        with self._send_lock:
            self._next += 1
            n = self._next
        box: queue.Queue = queue.Queue(1)
        self._waiting[n] = box
        try:
            return box.get(timeout=wait) if self.send({**message, "t": "do", "id": n}) else None
        except queue.Empty:
            return None
        finally:
            self._waiting.pop(n, None)

    def _accept(self, door: socket.socket) -> None:
        while not self.closed.is_set():
            try:
                s, _ = door.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(s,), daemon=True, name="suit-game").start()

    def _serve(self, s: socket.socket) -> None:
        mine = False
        try:
            s.settimeout(5)
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            lines = s.makefile("r", encoding="utf-8", errors="replace")
            hello = json.loads(lines.readline(4096) or "{}")
            if not hmac.compare_digest(str(hello.get("key", "")).encode(), self._key.encode()):
                return                                # not our mod
            s.sendall((json.dumps({"t": "welcome", "name": _name()}) + "\n").encode())
            s.settimeout(None)
            self.forge = bool(hello.get("forge"))
            self.printer = bool(hello.get("printer"))
            old, self.client, mine = self.client, s, True
            self._hang_up(old)
            self.state = {}
            self._joined()
            while line := lines.readline(65536):
                try:
                    self._got(json.loads(line))
                except Exception as e:                # one bad message must not end the link
                    print(f"[Suit] {e!r}")
        except (OSError, ValueError, AttributeError):
            pass
        finally:
            s.close()
            if mine and self.client is s:
                self.client, self.state = None, {}
                self._left()

    def _ping(self) -> None:
        while not self.closed.wait(PING):
            self.send({"t": "ping", "name": _name()})

    def _company(self) -> None:
        """Reminders when they come up, and now and then a remark nobody asked for."""
        next_remark, step = time.monotonic() + random.uniform(300, 480), 10
        while not self.closed.wait(step):
            try:
                if not self.client:
                    continue
                for text in _due(step):
                    self.quiet = time.monotonic()
                    _tell(f"Reminder: {text}")
                    _say(f'They asked to be reminded of this while playing: "{text}". Remind them now in one short sentence. {fresh_words()} Do not call any tools.')
                now, st = time.monotonic(), self.state
                talking = getattr(_ui, "speech_state", None)
                if now < next_remark or not speaks() or not st.get("world") or st.get("paused") or not st.get("suit"):
                    continue
                if now - max(self.quiet, self.asked, self._spoke) < 45 or st.get("hostiles") or callable(talking) and talking()[0]:
                    continue
                next_remark, self.quiet = now + random.uniform(320, 560), now
                facts = {k: st[k] for k in ("suit", "dimension", "planet", "y", "outside", "night", "raining", "food", "power_percent", "flying", "autopilot", "missiles") if k in st}
                _say(f"You are riding along in the user's Minecraft suit. Readings: {json.dumps(facts)}. Say one short thing, unasked, about "
                     f"{random.choice(REMARKS)}. Only use facts from the readings. {fresh_words()} Do not call any tools.")
            except Exception as e:                    # company is a nicety; the link matters more
                print(f"[Suit] {e!r}")

    # ── what the game tells us ──
    def _joined(self) -> None:
        global note
        note = ""
        _log("SYS: Suit connected.")
        self.quiet = time.monotonic()
        if self.quiet - _greeted.get(_name(), -999) < 120:      # reconnected: they know
            return
        _greeted[_name()] = self.quiet
        _say("You have just been linked to the armoured suit the user wears in Minecraft (the Skyforge mod). "
             "You are its on-board voice now. Use the suit tool for anything about the suit, the flight or what is "
             "around them, and never invent readings. Say one short line that the suit link is up. Do not call any tools now.")

    def _left(self) -> None:
        global note
        if not self.closed.is_set():
            note = "Waiting for Minecraft…"
            _log("SYS: Minecraft closed the suit link. I'll reconnect when it is back.")

    def _got(self, m: dict) -> None:
        kind = m.get("t")
        if kind == "state":
            self.state = {k: v for k, v in m.items() if k != "t"}
        elif kind == "done":
            box = self._waiting.get(m.get("id"))
            if box:
                box.put_nowait(str(m.get("text", "")))
        elif kind == "chat":
            text = str(m.get("text", "")).strip()[:1000]
            ask = getattr(getattr(_ui, "_win", None), "on_text_command", None)
            if text and callable(ask):
                self.asked = time.monotonic()
                _log(f"You: {text}")
                threading.Thread(target=ask, args=(text,), daemon=True).start()
        elif kind == "picture":
            path, words = str(m.get("path", "")), str(m.get("text", ""))[:1000]
            if path:
                threading.Thread(target=from_picture, args=(path, words), daemon=True, name="suit-picture").start()
        elif kind in ("alert", "arrived", "failed", "auto"):
            self._alert(str(m.get("text", ""))[:200], kind)

    def _alert(self, text: str, kind: str) -> None:
        now, low = time.monotonic(), text.lower()
        urgent = kind != "alert" or any(u in low for u in _URGENT)
        if not text or not speaks() or self.state.get("paused"):
            return
        if "contact" in low:                          # mobs come and go all night
            if now - self._contact < 45:
                return
            self._contact = now
        if not urgent and now - max(self._spoke, self.quiet) < 6 and "lock" not in low:
            return
        try:
            self._alerts.put_nowait((now, text))
        except queue.Full:
            pass

    def _speak(self) -> None:
        """Say warnings one at a time, and never over a sentence that is already being said."""
        while not self.closed.is_set():
            try:
                born, text = self._alerts.get(timeout=1)
            except queue.Empty:
                continue
            talking = getattr(_ui, "speech_state", None)
            while callable(talking) and talking()[0] and time.monotonic() - born < 10:
                time.sleep(0.1)
            low = text.lower()
            if "power is getting low" in low or "reserve" in low:
                self.closed.wait(0.8)                 # a core just fitted reads empty for a moment
                if self.state.get("power_percent", 0) > 30:
                    continue
            if time.monotonic() - born >= 11 or not self.client:
                continue                              # old news
            self._spoke = self.quiet = time.monotonic()
            _say(f'The suit reports: "{text}" Tell the pilot in one short sentence. {fresh_words()} Do not call any tools.')
            self.closed.wait(2.5)


# ── not sounding like a recording ───────────────────────────────────────────
_said: collections.deque = collections.deque(maxlen=8)
_MOODS = ("Keep it dry.", "Say it warmly.", "Say it like a co-pilot who has seen worse.", "Be brisk.", "A little humour is fine.",
          "Add what you would do about it.", "Say it calmly.", "Use the place or the weather if it fits.")


def fresh_words() -> str:
    """How to say the next line, and what not to repeat."""
    recent = "; ".join(f'"{w}"' for w in list(_said)[-5:])
    return f"Use your own words. {random.choice(_MOODS)}" + (f" Don't reuse the wording or the opening of these: {recent}." if recent else "")


REMARKS = ("what they could do next with what the readings show", "something about the place, planet or time of day", "how the suit is doing",
           "one useful tip about flying or fighting in this suit", "a small idea for something to build or explore", "how the trip or fight has gone so far")


# ── reminders ───────────────────────────────────────────────────────────────
MOMENTS = {"night": "when night falls", "morning": "when the sun is up", "home": "when they are back home", "hungry": "when they get hungry",
           "land": "when they land", "planet": "when they reach another planet"}


def remind(text: str, minutes: float = 0, moment: str = "") -> str:
    """Bring something up later: after some minutes of play, or when something happens in the game."""
    text, moment = text.strip(), moment.strip().lower()
    if not text:
        return "What should I remind them of?"
    if moment not in MOMENTS and minutes <= 0:
        return "When? Give minutes, or one of: " + ", ".join(MOMENTS) + "."
    every = [r for r in _conf().get("reminders") or [] if isinstance(r, dict)][-19:]
    new = {"text": text[:200], "world": _world()}
    new |= {"moment": moment, "seen": _happening(moment, state())} if moment in MOMENTS else {"left": min(minutes, 1440) * 60}
    _save({"reminders": [*every, new]})
    return "I'll remind them " + (MOMENTS[moment] if moment in MOMENTS else f"in {minutes:g} minute{'' if minutes == 1 else 's'} of play") + "."


def reminders() -> list[str]:
    return [f"{r['text']} ({MOMENTS.get(r.get('moment')) or '%d min left' % (r.get('left', 0) // 60 + 1)})"
            for r in _conf().get("reminders") or [] if isinstance(r, dict) and r.get("text")]


def forget(text: str = "") -> str:
    every = _conf().get("reminders") or []
    keep = [r for r in every if text.strip().lower() not in str(r.get("text", "")).lower()] if text.strip() else []
    _save({"reminders": keep})
    return f"Dropped {len(every) - len(keep)} reminder{'' if len(every) - len(keep) == 1 else 's'}."


def _happening(moment: str, st: dict) -> bool:
    if moment in ("night", "morning"):
        return st.get("dimension") == "overworld" and bool(st.get("night")) == (moment == "night")
    if moment == "hungry":
        return float(st.get("food") or 20) <= 12
    if moment == "land":
        return "flying" in st and not st["flying"]
    if moment == "planet":
        return st.get("planet") not in (None, "", "earth")
    home = places().get("home")
    return bool(home and "x" in st and abs(st["x"] - home[0]) + abs(st["z"] - home[1]) < 24)


def _due(seconds: float) -> list[str]:
    """Which reminders have come up, with this much more play behind them. They are dropped as they are given."""
    every, st = [r for r in _conf().get("reminders") or [] if isinstance(r, dict)], state()
    if not every or not st.get("world") or st.get("paused"):
        return []
    out, keep, here = [], [], _world()
    for r in every:
        if r.get("moment"):
            # it has to start happening: "at night" said at night means the next one
            now = r.get("world") in (here, None) and _happening(r["moment"], st)
            if now and not r.get("seen"):
                out.append(r["text"])
                continue
            r = {**r, "seen": now if r.get("world") in (here, None) else r.get("seen")}
        else:
            r = {**r, "left": r.get("left", 0) - seconds}
            if r["left"] <= 0:
                out.append(r["text"])
                continue
        keep.append(r)
    if keep != every:
        _save({"reminders": keep})
    return out


def _log(text: str) -> None:
    write = getattr(_ui, "write_log", None)
    if callable(write):
        write(text)


def _say(text: str) -> None:
    say = getattr(_ui, "request_say", None)
    if callable(say):
        say(text)


# ── what the assistant says, into the helmet ────────────────────────────────
def heard(line: str) -> None:
    """Every line of the app's log passes here; the assistant's own words go to the suit."""
    s = _server
    if s is None or s.client is None:
        return
    who, _, words = str(line).partition(": ")
    typed = time.monotonic() - s.asked < 45
    if who.lower() == _name().lower() and words.strip():
        _said.append(" ".join(words.split())[:90])
    if who == "SYS" and words.startswith("I'm ") and time.monotonic() - s.asked < 3:
        pass                                          # "I'm asleep", "I'm not connected yet"
    elif who.lower() != _name().lower() or not words.strip():
        return
    elif not typed and time.monotonic() - s.quiet < 9:
        s.quiet = 0.0                                 # a warning the helmet already shows
        return
    s.asked = 0.0
    words = " ".join(words.split())
    s.send({"t": "say", "text": words[:1500], "lines": helmet_lines(words), "chat": typed})


def helmet_lines(words: str, room: int = 120, most: int = 3) -> list[str]:
    """Up to three short pieces, cut between sentences where possible."""
    out: list[str] = []
    for bit in re.split(r"(?<=[.!?])\s+", words):
        while len(bit) > room:
            cut = bit.rfind(" ", 0, room)
            cut = cut if cut > 0 else room
            out.append(bit[:cut])
            bit = bit[cut:].strip()
        if out and bit and len(out[-1]) + len(bit) < room:
            out[-1] += " " + bit
        elif bit:
            out.append(bit)
    if len(out) > most:
        out = out[:most]
        out[-1] = out[-1].rstrip(" .,") + "…"
    return out


# ── orders ──────────────────────────────────────────────────────────────────
def order(action: str, what: str = "", amount: float = 0, x=None, z=None) -> str:
    s = _server
    if s is None:
        return "The suit link is off. The user can press SUIT, or ask you to connect the suit."
    if s.client is None:
        return "The link is on but Minecraft hasn't connected. " + (note or "")
    s.quiet = time.monotonic()                        # our answer covers it: no separate remark
    message = {"action": action, "what": what, "amount": amount}
    if x is not None and z is not None:
        message |= {"x": x, "z": z}
    said = s.order(message)
    s.quiet = 0.0 if said is None else s.quiet - 5    # let what follows be announced soon
    if said is None:
        return "Minecraft didn't answer. It may be frozen or loading."
    return said + (" The game is paused, so it happens once they unpause." if s.state.get("paused") else "")


def forge(ask: dict, wait: float = 10.0) -> str:
    """Something for the in-game forge: build, change, remove, use a power…"""
    s = _server
    if s is None or s.client is None:
        return order("forge")                         # says what is missing
    if not s.forge:
        return ("The Skyforge in this game can't make new things yet. They need the newer Skyforge file: save it in Downloads, "
                "close Minecraft, turn SUIT off and on, then start the game.")
    if not s.state.get("world"):
        return "They aren't in a world yet."
    s.quiet = time.monotonic()
    said = s.order({"action": "forge", "forge": ask}, wait)
    s.quiet = 0.0 if said is None else s.quiet - 5
    if said is None:
        return ("The game is paused. Unpause and ask again." if s.state.get("paused") else "Minecraft didn't answer. It may be frozen or loading.")
    return said


def _kind(words: str) -> str:
    w = words.lower()
    return ("core" if re.search(r"\bcores?\b|reactor", w) else
            "mechanic" if re.search(r"mechanic|power|abilit|module|gadget", w) else "suit")


def picture(where: str, dropped: str = ""):
    """The picture they mean, as (image, None) or (None, what to tell them).
    `where`: file (given to the app or sent from the phone), clipboard, screen, camera, or a path."""
    import io
    from PIL import Image, ImageOps
    where, img = (where or "file").strip().strip('"'), None
    try:
        low = where.lower()
        if low == "clipboard":
            from PIL import ImageGrab
            got = ImageGrab.grabclipboard()
            if isinstance(got, list) and got:         # a file copied in Explorer
                got = Image.open(got[0])
            if not isinstance(got, Image.Image):
                return None, "There is no picture on the clipboard. Copy one, then ask again."
            img = got
        elif low == "screen":
            import mss
            with mss.mss() as grab:
                shot = grab.grab(grab.monitors[1] if len(grab.monitors) > 1 else grab.monitors[0])
                img = Image.frombytes("RGB", shot.size, shot.rgb)
        elif low == "camera":
            from plugins.camera_model import _grab_frames
            img = Image.open(io.BytesIO(_grab_frames(None, 1)[-1]))
        else:
            file = Path(where) if low not in ("file", "phone", "picture", "photo", "image", "true") else _given(dropped)
            if file is None or not file.is_file():
                return None, ("I don't have a picture. They can drop one on the app or on the game's forge screen, send one from the phone, "
                              "or copy one and say it is on the clipboard.")
            if file.suffix.lower() not in PICTURES:
                return None, f"{file.name} isn't a picture I can read."
            img = Image.open(file)
        img = ImageOps.exif_transpose(img)            # phone photos are often stored sideways
        img.thumbnail((1400, 1400))
        if img.mode in ("RGBA", "LA", "P"):           # a cut-out would turn black when saved
            img = img.convert("RGBA")
            back = Image.new("RGBA", img.size, "#8a8f98")
            back.alpha_composite(img)
            img = back
        return img.convert("RGB"), None
    except Exception as e:                            # a broken file, no camera, a screen that can't be read
        return None, f"I couldn't read that picture: {e}"


PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif")
SCHEMATICS = (".schem", ".schematic", ".litematic", ".nbt")


def _given(dropped: str, kinds: tuple = PICTURES) -> Path | None:
    """The newest picture (or schematic) they gave the app: dropped on its window, or sent from the phone in the last hour."""
    found = [Path(dropped)] if dropped and Path(dropped).suffix.lower() in kinds and Path(dropped).is_file() else []
    try:
        from dashboard.server import UPLOADS_DIR
        found += [f for f in Path(UPLOADS_DIR).iterdir()
                  if f.suffix.lower() in kinds and time.time() - f.stat().st_mtime < (3600 if not found else 120)]
    except Exception:
        pass                                          # the phone page isn't installed or never used
    phone = [f for f in found if str(f) != dropped]
    return max(phone, key=lambda f: f.stat().st_mtime) if phone else found[0] if found else None


def _tell(text: str) -> None:
    s = _server
    if s:
        s.send({"t": "say", "text": text, "lines": [text]})


def design(what: str, request: str, look: str = "", dropped: str = "", scratch: bool = False) -> str:
    """Invent a suit, core or mechanic from the user's words, or a suit from a picture, and make it in the game."""
    from core import suit_designer
    kind = what.strip().lower() if what.strip().lower() in ("suit", "core", "mechanic") else _kind(what or request)
    kind = "suit" if look or scratch else kind
    request = request.strip() or (what.strip() if what.strip().lower() != kind else "") or (
        "make it like the picture" if look else f"surprise me with a {kind}")
    names = forge({"op": "list"})                     # also finds out, before the wait, that the game can do this
    if not names.startswith("Designed suits"):
        return names
    if (look or scratch) and not printer():
        return NO_PRINTER
    img = None
    if look:
        img, wrong = picture(look, dropped)
        if img is None:
            return wrong
    _tell("Studying your picture…" if look else f"Designing your {kind}…")
    spec = suit_designer.design(kind, request, taken=names, picture=img, scratch=scratch, tell=_tell)
    if spec is None:
        return "The design model didn't answer, so nothing was made. Try again in a moment."
    ask = {"op": kind, "spec": spec}
    if look or scratch:
        ask["machine"] = True                         # built in front of them by the Suit Printer
    said = forge(ask)
    return f"{said} {suit_designer.summary(kind, spec)}" if said.startswith("Designed ") else said


NO_PRINTER = ("Making a suit from scratch needs the newer Skyforge (1.1.0). They save the file in Downloads, close Minecraft, "
              "turn SUIT off and on, then start the game.")


def printer() -> bool:
    """Does the game that is linked have the Suit Printer?"""
    s = _server
    return bool(s and s.printer)


def change(name: str, request: str, look: str = "", dropped: str = "") -> str:
    """Rework something that was designed before; every copy of it changes with it."""
    from core import suit_designer
    if not request.strip() and not look:
        return "What should change about it?"
    found = forge({"op": "describe", "name": name.strip()})
    try:
        old = json.loads(found)
        kind, spec = old["kind"], old["spec"]
    except (ValueError, KeyError, TypeError):
        return found
    img = None
    if look:
        if not printer():
            return NO_PRINTER
        img, wrong = picture(look, dropped)
        if img is None:
            return wrong
    new = suit_designer.design(kind, request or "make it look like the picture", old=spec, picture=img, tell=_tell)
    if new is None:
        return "The design model didn't answer, so nothing was changed. Try again in a moment."
    said = forge({"op": kind, "name": spec["name"], "spec": new})
    changed = ", ".join(k for k in new if new[k] != spec.get(k))
    return f"{said} Changed: {changed or 'nothing'}."


def house(style: str, size: str = "", material: str = "", count: float = 1) -> str:
    """Have the nano suit's autopilot put up a house, or pause, continue or cancel that."""
    return forge({"op": "house", "name": style.strip().lower() or "house", "size": size.strip().lower(),
                  "material": material.strip().lower(), "count": int(max(1, min(count or 1, 10)))})


def schematic(what: str = "", dropped: str = "", auto: bool = False) -> str:
    """Build a schematic file: a path, one they gave the app or the phone, or the name of one in Downloads or the game."""
    file = Path(what.strip().strip('"')) if what.strip() else None
    if file is not None and not (file.suffix.lower() in SCHEMATICS and file.is_file()):
        file = None
    if file is None:
        given = _given(dropped, SCHEMATICS)
        low = what.strip().lower()
        if given and (low in ("", "file", "phone", "schematic", "it") or low in given.name.lower()):
            file = given
    return forge({"op": "schematic", "name": str(file) if file else what.strip(), "place": "auto" if auto else "choose"}, 40)


_working = threading.Lock()


def in_background(make, *args) -> str:
    """A suit made from a picture takes minutes, so the talking goes on meanwhile. The result is told when it is there."""
    if not _working.acquire(blocking=False):
        return "I'm still working on the last suit. One at a time."

    def work():
        try:
            said = make(*args)
        except Exception as e:
            said = f"The design didn't work out: {e}"
        finally:
            _working.release()
        _report(said)

    threading.Thread(target=work, daemon=True, name="suit-design").start()
    return "Started. It takes one to three minutes; they can keep playing, and I'll say when it is ready."


def from_picture(path: str, words: str) -> None:
    """A picture handed over with the mouse, in the game or in the suit window. Answers out loud and in the game."""
    said = in_background(design, "suit", words, path)
    if not said.startswith("Started"):
        _report(said)


def _report(said: str) -> None:
    _log(f"Suit: {said}")
    _tell(said.split(". ")[0][:180])
    ask = getattr(_ui, "request_say", None)
    if callable(ask):
        ask(f'The suit forge reports: "{said[:500]}" Tell the user in one or two short sentences. Do not call any tools.')


def _world() -> str:
    st = state()
    return f"{st.get('where', '')}|{st.get('dimension', '')}"


def places() -> dict:
    return dict((_conf().get("places") or {}).get(_world(), {}))


def mark(name: str) -> str:
    st, name = state(), name.strip().lower() or "home"
    if "x" not in st:
        return "They aren't in a world, so there is nowhere to save."
    every = dict(_conf().get("places") or {})
    every[_world()] = {**every.get(_world(), {}), name: [st["x"], st["z"]]}
    _save({"places": every})
    return f"Saved this spot as {name}."


def go(name: str, x=None, z=None) -> str:
    if x is None or z is None:
        known, name = places(), name.strip().lower() or "home"
        if name not in known:
            return (f"No place called {name} is saved in this world. Saved: {', '.join(known) or 'none'}. "
                    "They can stand somewhere and say 'mark this as home', or give x and z.")
        x, z = known[name]
    return order("go", name, 0, x, z)
