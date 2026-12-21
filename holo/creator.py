"""Creator: holograms made of separate parts you can grab, pull apart, spin and keep.

A scene is plain data (never code), so anything Ultron designs is safe to load:
{"title": ..., "parts": [{"name", "shape", "x","y","z", "sx","sy","sz", "rx","ry","rz",
  "color", "label", "spin": [deg/s, deg/s, deg/s], "orbit": {"around": name, "speed": deg/s}}]}
"""
from __future__ import annotations

import json
import math
import re
import threading
from pathlib import Path

import numpy as np
from PyQt6.QtCore import QLineF
from PyQt6.QtGui import QColor

from core import holo as H
from holo.base import Button, glow, text
from holo.science import Orbit

FOLDER = Path(__file__).resolve().parent.parent / "memory" / "holo" / "scenes"

PROMPT = """Design an interactive hologram of: {what}
It is built from simple parts that the user grabs, pulls apart and inspects, so give every real
component its own part with a short name. Coordinates: x right, y DOWN, z away, within about -1.2..1.2.
If this names a character, helmet, vehicle or prop from a film, game or comic, design an ORIGINAL one
of the same type with your own shapes and colours instead, and title it as your own design.
Reply with JSON only:
{{"title":"...","parts":[{{"name":"wheel 1","shape":"sphere|cube|cylinder|pyramid|ring",
"x":0,"y":0,"z":0,"sx":0.3,"sy":0.3,"sz":0.3,"rx":0,"ry":0,"rz":0,"color":"#22d3ff",
"label":"Wheel","spin":[0,0,0],"orbit":{{"around":"sun","speed":20}}}}]}}
6 to 45 parts. sx/sy/sz are half-sizes; rotations in degrees. spin (degrees per second) and orbit
are optional: use them only for things that really move."""


def _n(d: dict, key: str, default: float = 0.0, limit: float = 3.0) -> float:
    try:
        v = float(d.get(key, default))
        return max(-limit, min(limit, v)) if math.isfinite(v) else default
    except (TypeError, ValueError):
        return default


def make_parts(scene: dict) -> list[dict]:
    out = []
    for i, raw in enumerate((scene or {}).get("parts", [])[:60]):
        if not isinstance(raw, dict) or raw.get("shape") not in H._MESHES:
            continue
        col = str(raw.get("color") or "#22d3ff")
        spin = raw.get("spin") if isinstance(raw.get("spin"), list) else []
        orbit = raw.get("orbit") if isinstance(raw.get("orbit"), dict) else None
        out.append({
            "name": str(raw.get("name") or f"part {i + 1}")[:30], "shape": raw["shape"],
            "home": np.array([_n(raw, "x"), _n(raw, "y"), _n(raw, "z")]),
            "size": np.array([_n(raw, "sx", .3), _n(raw, "sy", .3), _n(raw, "sz", .3)]),
            "rot": np.radians([_n(raw, k, 0, 360) for k in ("rx", "ry", "rz")]),
            "color": col if QColor(col).isValid() else "#22d3ff", "label": str(raw.get("label") or "")[:30],
            "spin": np.radians([_n({"v": v}, "v", 0, 360) for v in (spin + [0, 0, 0])[:3]]),
            "orbit": (str(orbit.get("around", "")), math.radians(_n(orbit, "speed", 20, 360))) if orbit else None,
            "moved": np.zeros(3), "scale": 1.0})
    return out


def _p(name, shape, x=0, y=0, z=0, s=(.2, .2, .2), color="#22d3ff", label="", **more):
    return {"name": name, "shape": shape, "x": x, "y": y, "z": z, "sx": s[0], "sy": s[1], "sz": s[2],
            "color": color, "label": label, **more}


def built_in() -> list[dict]:
    robot = [_p("torso", "cube", 0, 0, 0, (.35, .42, .22), label="Torso"),
             _p("head", "sphere", 0, -.68, 0, (.22, .2, .2), "#ffd166", "Head"),
             _p("core", "ring", 0, -.08, -.26, (.14, .14, .05), "#ff5d8f", "Power core", spin=[0, 0, 90])]
    for side, x in (("left", -1), ("right", 1)):
        robot += [_p(f"{side} arm", "cylinder", x * .55, -.05, 0, (.1, .38, .1), label=f"{side.title()} arm"),
                  _p(f"{side} hand", "cube", x * .55, .44, 0, (.11, .09, .09), "#ffd166"),
                  _p(f"{side} leg", "cylinder", x * .19, .76, 0, (.12, .33, .12), label=f"{side.title()} leg")]
    rocket = [_p("nose", "pyramid", 0, -.95, 0, (.28, .3, .28), "#ff5d8f", "Nose cone"),
              _p("capsule", "cylinder", 0, -.45, 0, (.26, .2, .26), "#ffd166", "Capsule"),
              _p("tank", "cylinder", 0, .15, 0, (.26, .4, .26), label="Fuel tank"),
              _p("engine", "pyramid", 0, .75, 0, (.22, .2, .22), "#c59bff", "Engine")]
    rocket += [_p(f"fin {i + 1}", "cube", .38 * math.cos(i * 2.094), .45, .38 * math.sin(i * 2.094),
                  (.13, .2, .03), "#7dffa0", ry=-i * 120) for i in range(3)]
    solar = [_p("sun", "sphere", s=(.28, .28, .28), color="#ffd166", label="Sun", spin=[0, 12, 0])]
    for name, r, size, col, speed in (("Mercury", .45, .05, "#b0b8c4", 80), ("Venus", .62, .08, "#ffb45c", 55),
                                      ("Earth", .82, .09, "#22d3ff", 40), ("Mars", 1.02, .07, "#ff5d6c", 30),
                                      ("Jupiter", 1.35, .17, "#e8c39e", 16)):
        solar.append(_p(name, "sphere", r, 0, 0, (size,) * 3, col, name, orbit={"around": "sun", "speed": speed}))
    helix = []
    for i in range(14):
        a, y = i * .55, -1.05 + i * .16
        x, z = .45 * math.cos(a), .45 * math.sin(a)
        helix += [_p(f"base {i + 1}a", "sphere", x, y, z, (.08,) * 3, "#22d3ff"),
                  _p(f"base {i + 1}b", "sphere", -x, y, -z, (.08,) * 3, "#ff5d8f"),
                  _p(f"bond {i + 1}", "cube", 0, y, 0, (.42, .012, .012), "#7dffa0", ry=-math.degrees(a))]
    aegis = [_p("helmet", "sphere", 0, -.92, 0, (.19, .21, .19), "#7de8ff", "Helmet"),
             _p("visor", "cube", 0, -.92, -.19, (.13, .03, .02), "#ffffff"),
             _p("chest", "cube", 0, -.38, 0, (.34, .25, .2), "#4fb8a8", "Chest plate"),
             _p("cell", "pyramid", 0, -.4, -.24, (.07, .11, .05), "#7dffa0", "Power cell", spin=[0, 90, 0]),
             _p("waist", "cylinder", 0, -.02, 0, (.24, .1, .17), "#8b98a8", "Waist joint")]
    for side, x in (("left", -1), ("right", 1)):
        aegis += [_p(f"{side} shoulder", "pyramid", x * .5, -.62, 0, (.17, .13, .17), "#c59bff", "Shoulder"),
                  _p(f"{side} elbow", "ring", x * .56, -.18, 0, (.09, .09, .09), "#ffd166"),
                  _p(f"{side} upper arm", "cylinder", x * .55, -.38, 0, (.09, .17, .09), "#4fb8a8"),
                  _p(f"{side} gauntlet", "cylinder", x * .6, .06, 0, (.11, .18, .11), "#7de8ff", "Gauntlet"),
                  _p(f"{side} thigh", "cylinder", x * .18, .3, 0, (.12, .2, .12), "#4fb8a8"),
                  _p(f"{side} knee", "sphere", x * .18, .55, 0, (.08, .08, .08), "#ffd166"),
                  _p(f"{side} greave", "cylinder", x * .18, .78, 0, (.11, .2, .11), "#7de8ff"),
                  _p(f"{side} boot", "cube", x * .18, 1.05, -.06, (.13, .07, .2), "#c59bff", "Boot")]
    arm = [_p("base", "cylinder", 0, .85, 0, (.4, .1, .4), "#8b98a8", "Base"),
           _p("turntable", "ring", 0, .7, 0, (.28, .08, .28), "#ffd166", "Turntable", spin=[0, 30, 0]),
           _p("lower link", "cube", -.12, .3, 0, (.09, .4, .09), label="Lower link", rz=-18),
           _p("elbow motor", "sphere", -.27, -.12, 0, (.14, .14, .14), "#ffd166", "Elbow motor"),
           _p("upper link", "cube", .1, -.34, 0, (.4, .08, .08), label="Upper link", rz=-28),
           _p("wrist", "ring", .47, -.55, 0, (.11, .11, .11), "#c59bff", "Wrist"),
           _p("finger a", "cube", .6, -.73, 0, (.03, .14, .03), "#7dffa0", "Gripper", rz=22),
           _p("finger b", "cube", .7, -.55, 0, (.14, .03, .03), "#7dffa0", rz=-22)]
    for part in aegis:                     # a tall suit: fit it between the tabs and buttons
        part["y"] *= .78
        part["sy"] *= .85
    return [{"title": "Robot (grab the parts)", "parts": robot}, {"title": "Rocket", "parts": rocket},
            {"title": "Solar system (not to scale)", "parts": solar}, {"title": "DNA double helix", "parts": helix},
            {"title": "Aegis frame suit", "parts": aegis}, {"title": "Robotic arm", "parts": arm}]


class Creator(Orbit):
    name, category, order = "Creator", "Create", 0
    help = "pinch parts to move them (both hands at once) · same part with two hands = resize · fist = pull apart"
    RADIUS = .24

    def __init__(self, lab=None):
        super().__init__(lab)
        self.parts: list = []
        self.title, self.raw, self.index = "", {}, 0
        self.explode = self.target = 0.0
        self.frozen = False
        self.clock = 0.0
        self.then = None
        self.grab: dict = {}
        self.yaw, self.pitch = .5, .25
        self.aspect = 16 / 9
        row = [("Next", self.next), ("Pull apart", lambda: self.gesture("activate")),
               ("Freeze", lambda: setattr(self, "frozen", not self.frozen)), ("Reset", self.reset),
               ("Save", self.save), ("Scan object", self.scan)]
        for i, (label, fn) in enumerate(row):
            self.buttons.append(Button(label, .25 + i * .1, .92, fn, w=.092,
                                       on=(lambda: self.frozen) if label == "Freeze" else None))
        self.load(built_in()[0])

    # ── scenes ──
    def load(self, scene: dict) -> bool:
        parts = make_parts(scene)
        if not parts:
            return False
        self.parts, self.raw = parts, scene
        self.title = str(scene.get("title") or "Hologram")[:60]
        self.explode = self.target = self.clock = 0.0
        self.grab = {}
        return True

    def library(self) -> list[dict]:
        saved = []
        for f in sorted(FOLDER.glob("*.json")) if FOLDER.is_dir() else []:
            try:
                saved.append(json.loads(f.read_text(encoding="utf-8")))
            except Exception:
                continue
        return built_in() + saved

    def next(self, step: int = 1):
        lib = self.library()
        self.index = (self.index + step) % len(lib)
        self.load(lib[self.index])

    def open_saved(self, name: str) -> bool:
        words = name.lower().split()
        for i, s in enumerate(self.library()):
            if words and all(w in str(s.get("title", "")).lower() for w in words):
                self.index = i
                return self.load(s)
        return False

    def save(self) -> str:
        FOLDER.mkdir(parents=True, exist_ok=True)
        slug = re.sub(r"[^a-z0-9]+", "-", self.title.lower()).strip("-")[:40] or "hologram"
        (FOLDER / f"{slug}.json").write_text(json.dumps(self.raw), encoding="utf-8")
        self.say(f"saved '{self.title}' — ask for it by name any time")
        return slug

    def reset(self):
        self.load(self.raw)

    def _ask(self, contents, doing: str) -> None:
        self.title = f"{doing}…"

        def go():
            try:
                from core import gemini
                data = gemini.as_json(contents, tier=gemini.SMART, timeout_ms=60_000)
                if not self.load(data):
                    self.title = "that design didn't work — ask me again"
            except Exception as e:
                self.title = f"design failed: {e}"
        threading.Thread(target=go, daemon=True, name="holo-create").start()

    def design(self, what: str) -> None:
        self._ask(PROMPT.format(what=what[:300]), f"designing {what[:50]}")

    def scan(self):
        """Hold something up to the camera: it becomes a hologram of that object."""
        frame = getattr(getattr(self.lab, "feed", None), "frame", None)
        if frame is None:
            self.say("I need the camera for that")
            return
        import cv2
        from google.genai import types
        ok, jpg = cv2.imencode(".jpg", cv2.cvtColor(frame, cv2.COLOR_RGB2BGR))
        if ok:
            self._ask([types.Part.from_bytes(data=jpg.tobytes(), mime_type="image/jpeg"),
                       PROMPT.format(what="the main object being held up or shown in this photo "
                                          "(ignore the person; never model their face or body)")],
                      "looking at your object")

    # ── geometry ──
    def centres(self, parts=None) -> list:
        parts = self.parts if parts is None else parts
        out = []
        for part in parts:
            c = part["home"] + part["moved"]
            if part["orbit"]:
                hub = next((o["home"] + o["moved"] for o in parts if o["name"] == part["orbit"][0]), np.zeros(3))
                a = self.clock * part["orbit"][1]
                c = hub + H.rotation(0, a, 0) @ (c - hub)
            out.append(c * (1 + self.explode * .9))
        return out

    def vertices(self, part, centre):
        rot = part["rot"] + part["spin"] * self.clock
        v = H._MESHES[part["shape"]][0] * part["size"] * part["scale"]
        return v @ H.rotation(*rot).T + centre

    def screen(self, pts, aspect):
        """Model points → fractions of the view (matches Orbit.project)."""
        v = np.asarray(pts, float) @ H.rotation(self.pitch, self.yaw, 0).T
        k = 4.0 / (4.0 + v[:, 2])
        r = self.RADIUS * self.zoom * k
        return np.c_[.5 + v[:, 0] * r / aspect, .48 + v[:, 1] * r, v[:, 2]]

    def gesture(self, action):
        if action == "activate":
            self.target = 0.0 if self.target else 1.0
        elif action in ("next_tool", "previous_tool"):
            self.next(1 if action == "next_tool" else -1)
        elif action == "undo":
            self.reset()

    def hands(self, hands, aspect, now):
        self.aspect = aspect
        dt = min(.1, now - self.then) if self.then else 0.0
        self.then = now
        if not self.frozen:
            self.clock += dt
        self.explode += (self.target - self.explode) * min(1.0, dt * 6)
        pin = [h for h in hands if h.pinch]
        for k in [k for k in self.grab if k not in {h.key for h in pin}]:
            self.grab.pop(k)
        for h in pin:
            if h.key not in self.grab:
                pos = self.screen(self.centres(), aspect) if self.parts else []
                dist = [math.hypot((p[0] - h.x) * aspect, p[1] - h.y) for p in pos]
                i = int(np.argmin(dist)) if dist else -1
                hit = i >= 0 and dist[i] < .07 + .2 * float(self.parts[i]["size"].max()) * self.zoom
                self.grab[h.key] = {"part": self.parts[i] if hit else None, "last": (h.x, h.y), "spread": None}
        held = [(h, self.grab[h.key]) for h in pin]
        same = len(held) == 2 and held[0][1]["part"] is held[1][1]["part"]
        if same:                                    # resize that part, or zoom everything
            d = math.hypot((pin[0].x - pin[1].x) * aspect, pin[0].y - pin[1].y)
            g = held[0][1]
            if g["spread"]:
                k = d / max(.01, g["spread"])
                if g["part"] is not None:
                    g["part"]["scale"] = max(.2, min(5.0, g["part"]["scale"] * k))
                else:
                    self.zoom = max(.4, min(3.0, self.zoom * k))
            g["spread"] = d
        for h, g in held:
            dx, dy = h.x - g["last"][0], h.y - g["last"][1]
            g["last"] = (h.x, h.y)
            if same:
                continue
            g["spread"] = None
            if g["part"] is not None:
                r = self.RADIUS * self.zoom * (1 + self.explode * .9)
                delta = np.array([dx * aspect / r, dy / r, 0.0]) @ H.rotation(self.pitch, self.yaw, 0)
                g["part"]["moved"] = g["part"]["moved"] + delta
            else:
                self.yaw += dx * 5
                self.pitch = max(-1.4, min(1.4, self.pitch + dy * 5))

    def paint(self, p, W, H_, main):
        parts = self.parts                  # a new design can arrive while we draw
        if parts:
            centres = self.centres(parts)
            order = sorted(range(len(parts)), key=lambda i: -self.screen([centres[i]], W / H_)[0][2])
            held = [g["part"] for g in self.grab.values()]
            for i in order:
                part = parts[i]
                s = self.screen(self.vertices(part, centres[i]), W / H_) * (W, H_, 1)
                edges = H._MESHES[part["shape"]][2]
                glow(p, [QLineF(s[a][0], s[a][1], s[b][0], s[b][1]) for a, b in edges],
                     "#ffffff" if any(part is h for h in held) else part["color"], .8)
                if part["label"]:
                    c = self.screen([centres[i]], W / H_)[0]
                    text(p, c[0] * W, c[1] * H_, part["label"], "#ffffff", 9, bold=False)
        for b in self.buttons:
            b.paint(p, W, H_, main)
        text(p, W / 2, H_ * .85, self.title, main, 12, 700)
