"""
gui/holo_lab.py — the Holo Lab window: your camera, with things of light on it.
The experiences themselves live in holo/ (one module each, picked up automatically).

The camera is read and hands are found on a worker thread; the window only
paints. No camera (or none free)? The mouse works as a hand: hold the button to
pinch. Nothing from the camera is saved or sent anywhere.

Pinch the tabs at the top to change area and experience; an open-palm swipe changes tool.
Keys: 1-9 experience · Z undo · S save · C calibrate · + / - sensitivity · F full screen · Esc close
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QImage, QPainter, QPen
from PyQt6.QtWidgets import QWidget

from core import holo
import holo as lab_modules
from holo.fx import Bloom, Effects
from holo.base import CATEGORIES, Button, Looper
from gui.theme import C

_BONES = ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (5, 9, 10, 11, 12), (9, 13, 14, 15, 16), (13, 17, 18, 19, 20), (0, 17))


class CameraFeed:
    """Newest camera frame and the hands in it."""
    _device = threading.Lock()       # never open the camera while an old window still holds it

    def __init__(self):
        self.frame = None                # RGB array
        self.found: list = []
        self.stamp = 0
        self.problem = "starting the camera…"
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True, name="holo-camera")
        self.thread.start()

    def _open(self):
        import cv2
        from core import cameras
        index = cameras.chosen()
        index = 0 if index is None else index
        cap = cameras.open_fast(index, (1280, 720, 30))
        if cap is None:
            cap = cv2.VideoCapture(index, cameras.backend())
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        return cap

    def _run(self) -> None:
        while not self._device.acquire(timeout=0.1):
            if self._stop.is_set():
                return
        try:
            self._capture()
        finally:
            self._device.release()

    def _capture(self) -> None:
        cap = None
        try:
            import cv2
            from core.handtrack import HandTracker
            tracker = HandTracker()
            if self._stop.is_set():
                return
            cap = self._open()
            misses = 0
            while not self._stop.is_set():
                ok, bgr = cap.read()
                if not ok:
                    misses += 1
                    if misses > 40:
                        self.problem = "no picture from the camera (is another app using it?) — the mouse works as a hand"
                        self.frame, self.found = None, []
                    time.sleep(0.05)
                    continue
                misses = 0
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                found = tracker.find(rgb)
                self.frame, self.found, self.problem = rgb, found, ""
                self.stamp += 1
        except Exception as e:
            self.problem = f"camera unavailable ({e}) — the mouse works as a hand"
        finally:
            if cap is not None:
                cap.release()

    def close(self) -> None:
        self._stop.set()
        self.thread.join(timeout=2.0)


# what each gesture does; change them in memory/holo/settings.json or by asking
GESTURES = {"fist": "activate", "swipe_right": "next_tool", "swipe_left": "previous_tool",
            "two_fists": "undo", "open_hold": "none"}
ACTIONS = ("activate", "next_tool", "previous_tool", "next_experience", "undo", "none")
SETTINGS = Path(__file__).resolve().parent.parent / "memory" / "holo" / "settings.json"


def settings() -> dict:
    try:
        d = json.loads(SETTINGS.read_text(encoding="utf-8"))
    except Exception:
        d = {}
    return {"sensitivity": float(d.get("sensitivity", 1.0)), "gestures": {**GESTURES, **(d.get("gestures") or {})}}


def save_settings(d: dict) -> None:
    SETTINGS.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(d, indent=1), encoding="utf-8")


class Gestures:
    """Hand shapes over time → the owner's actions (fist, swipe, two fists, held palm)."""

    def __init__(self, mapping: dict):
        self.map = mapping
        self.since: dict = {}             # hand → (shape, when it started, done)
        self.trail: dict = {}
        self.cooldown = 0.0

    def read(self, hands, now: float) -> list[str]:
        out = []
        if len(hands) == 2 and all(h.gesture == "fist" for h in hands) and now > self.cooldown:
            self.cooldown = now + 1.2
            return [self.map.get("two_fists", "none")]
        for h in hands:
            shape, start, done = self.since.get(h.key, ("", now, False))
            if shape != h.gesture:
                shape, start, done = h.gesture, now, False
            if not done and now > self.cooldown:
                if shape == "fist" and now - start > .45:
                    out.append(self.map.get("fist", "none"))
                    done = True
                elif shape == "open" and now - start > 1.6:
                    out.append(self.map.get("open_hold", "none"))
                    done = True
            self.since[h.key] = (shape, start, done)
            trail = [t for t in self.trail.get(h.key, []) if now - t[0] < .3] if shape == "open" else []
            trail.append((now, h.x, h.y))
            self.trail[h.key] = trail
            if shape == "open" and len(trail) > 2 and now > self.cooldown:
                dx, dy = h.x - trail[0][1], h.y - trail[0][2]
                if abs(dx) > .22 and abs(dy) < .12:
                    out.append(self.map.get("swipe_right" if dx > 0 else "swipe_left", "none"))
                    self.cooldown, self.trail[h.key] = now + .8, []
        return [a for a in out if a != "none"]


class HoloLab(QWidget):
    def __init__(self, parent=None, feed=None, sound: bool = True):
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("Holo Lab")
        self.resize(1200, 700)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.feed = feed
        self._own_feed = feed is None
        self._sound = sound
        self.synth = None
        self.message = ""
        self._message_at = 0.0
        cfg = settings()
        self.reader = holo.HandReader()
        self.reader.sensitivity = cfg["sensitivity"]
        self.gestures = Gestures(cfg["gestures"])
        self.experiences = [cls(self) for cls in lab_modules.load()]
        self.current = self.experiences[0]
        self.hands: list[holo.Hand] = []
        self.tab_down: set = set()
        self.world = None                # shared physics, made when first needed
        self.live = False                # on screen and reading the camera
        self.fx = Effects()
        self.bloom = Bloom()
        self.gestures_on = True
        self.capture = False             # hands are driving the PC: ignore tabs and gestures
        self._normal = None
        self._calibrate: list | None = None
        self._seen = 0
        self._mouse = None               # (x, y, pressed, tool)
        self._build_tabs()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

    # ── choosing what to do ──
    def _build_tabs(self) -> None:
        cats = [c for c in CATEGORIES if any(e.category == c for e in self.experiences)]
        cats += sorted({e.category for e in self.experiences} - set(cats))
        self.tabs = [Button(c.upper(), .045 + i * .082, .035, lambda c=c: self.pick_category(c), w=.078, h=.05,
                            on=lambda c=c: self.current.category == c) for i, c in enumerate(cats)]
        mine = [e for e in self.experiences if e.category == self.current.category]
        if len(mine) > 1:
            self.tabs += [Button(e.name, .72 + (i % 3) * .105, .035 + (i // 3) * .057,
                                 lambda e=e: self.pick(e), w=.1, h=.05, colour="#ffd166",
                                 on=lambda e=e: self.current is e) for i, e in enumerate(mine)]
        if self.current.category == "Music":
            looping = lambda: getattr(self.synth, "state", "idle") != "idle"
            self.tabs += [Button("Loop", .84, .93, self.loop, w=.09, colour="#ff5d8f", on=looping),
                          Button("Clear loop", .94, .93, self.loop_clear, w=.09, colour="#ff5d8f")]

    def loop(self) -> None:
        if isinstance(self.synth, Looper):
            self.message = self.synth.toggle()

    def loop_clear(self) -> None:
        if isinstance(self.synth, Looper):
            self.synth.clear()
            self.message = "loop cleared"

    def capture_hands(self, on: bool) -> None:
        """While your hands drive the PC the window shrinks into a corner and stays on top."""
        self.capture = on
        QTimer.singleShot(0, self._resize_for_capture)      # not in the middle of a click or frame

    def _resize_for_capture(self) -> None:
        on = self.capture
        if not self.isVisible():
            return
        if on:
            self._normal = self.geometry()
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
            screen = self.screen().availableGeometry()
            self.setGeometry(screen.right() - 440, screen.bottom() - 270, 420, 240)
        else:
            self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, False)
            if self._normal is not None:
                self.setGeometry(self._normal)
        self.show()

    def pick(self, experience) -> None:
        if experience is not self.current:
            self.current.close()
        self.fx.clear()
        if self.world is not None:
            self.world.events.clear()
        self.current = experience
        self.current._down = set(self.tab_down)
        self.message = experience.help
        self._build_tabs()

    def pick_category(self, category: str) -> None:
        self.pick(next(e for e in self.experiences if e.category == category))

    def set_mode(self, mode: str) -> None:
        """By name or area: 'draw', 'piano', 'music', 'globe', 'build', 'strings'…"""
        m = str(mode or "").strip().lower()
        m = {"planets": "solar system", "planet": "solar system", "suns": "solar system", "anime": "anime arena",
             "mix": "elements", "domain": "arcana", "realm": "arcana", "cursed energy": "arcana", "powers lab": "arcana",
             "elemental": "elements", "sandbox": "god mode", "armor": "creator", "armour": "creator",
             "command": "command mode", "reactor": "star core", "sand": "sand & water", "water": "sand & water",
             "beats": "beat maker", "gear": "gears", "kaleidoscope": "symmetry", "game": "games", "tower defense": "core keepers", "tower defence": "core keepers",
             "archery": "sky range", "space": "comet guard", "puzzle": "light paths", "magic": "rune duel",
             "spells": "rune duel", "lightning": "powers", "portal": "powers", "superpowers": "powers", "mouse": "air mouse",
             "volume": "volume & slides", "slides": "volume & slides", "launcher": "symbol launcher",
             "robot": "creator", "solar system": "creator", "dna": "creator",
             "build": "solids", "strings": "laser harp", "harp": "laser harp", "earth": "globe",
             "particles": "particle lab", "physics": "physics sandbox", "drawing": "draw",
             "anatomy": "models", "model": "models", "molecule": "molecules"}.get(m, m)
        hit = next((e for e in self.experiences if e.name.lower() == m), None) or \
            next((e for e in self.experiences if e.category.lower() == m), None)
        if hit:
            self.pick(hit)

    def experience(self, name: str):
        return next((e for e in self.experiences if e.name == name), None)

    # ── lifetime: the camera and speaker are only held while the window is open ──
    def showEvent(self, e):
        if self.feed is None:
            self.feed = CameraFeed()
        if self._sound and self.synth is None:
            self.synth = Looper(holo.Synth())
        self.timer.start(33)
        self.live = True
        super().showEvent(e)

    def closeEvent(self, e):
        self.live = False
        self.timer.stop()
        for experience in self.experiences:          # lets go of the mouse if it was held
            experience.close()
        if self._own_feed and self.feed is not None:
            self.feed.close()
            self.feed = None
        if self.synth is not None:
            self.synth.close()
            self.synth = None
        super().closeEvent(e)

    # ── one frame ──
    def tick(self) -> None:
        now = time.monotonic()
        feed = self.feed
        if feed is not None and feed.frame is not None:
            if feed.stamp != self._seen:
                self._seen = feed.stamp
                h, w = feed.frame.shape[:2]
                self.hands = self.reader.read(feed.found, w, h)
                self._calibration(feed.found, now)
        else:
            self.hands = []
        hands = list(self.hands)
        if self._mouse:
            x, y, down, tool = self._mouse
            if down or not hands:
                hands.append(holo.Hand("mouse", tool == "pinch" and down, x, y, 0.0, [(x, y)] * 5,
                                       ("pinch" if tool == "pinch" else tool) if down else "other"))
        rest = []
        for h in hands:                          # the tabs come first
            if self.capture or not h.pinch:
                self.tab_down.discard(h.key)
                rest.append(h)
                continue
            if h.key in self.tab_down:
                continue
            tab = next((b for b in self.tabs if b.hit(h.x, h.y)), None)
            if tab:
                self.tab_down.add(h.key)
                tab.action()
                continue
            rest.append(h)
        quiet = self.capture or not self.gestures_on or self.current.own_gestures
        for action in ([] if quiet else self.gestures.read(rest, now)):
            if action == "next_experience":
                self.pick(self.experiences[(self.experiences.index(self.current) + 1) % len(self.experiences)])
            else:
                self.current.gesture(action)
        try:
            self.current.update(rest, self.width() / max(1, self.height()), now)
        except Exception as e:
            self.message = f"{self.current.name} had a problem: {e}"
        if isinstance(self.synth, Looper):
            self.synth.tick(now)
        self._effects(rest)
        if self.message and not self._message_at:
            self._message_at = now
        self.update()

    def _effects(self, hands) -> None:
        aspect = self.width() / max(1, self.height())
        if self.world is not None and self.world.events:
            for x, y, colour, size in self.world.events:
                self.fx.boom(x / aspect, y, colour, size * .7, aspect, ring=False)
            self.world.events.clear()
        colours = {"pinch": "#ffd166", "point": "#c59bff", "fist": "#ff5d8f"}
        for h in hands:
            if h.tips and h.key != "mouse":
                x, y = h.tips[1] if len(h.tips) > 1 else h.tips[0]
                self.fx.trail(h.key, x, y, colours.get(h.gesture, "#22d3ff"))
        self.fx.update({h.key for h in hands})

    def calibrate(self) -> None:
        """Hold a comfortable pinch for 3 seconds: your pinch becomes the threshold."""
        self._calibrate = [time.monotonic() + 3.0, []]
        self.message = "hold a pinch now…"

    def _calibration(self, found, now) -> None:
        if not self._calibrate:
            return
        end, gaps = self._calibrate
        for h in found[:1]:
            p = h["points"]
            gaps.append(float(((p[4] - p[8]) ** 2).sum() ** .5 / max(1.0, ((p[9] - p[0]) ** 2).sum() ** .5)))
        if now >= end:
            self._calibrate = None
            if len(gaps) < 8:
                self.message = "I couldn't see your hand: try again"
                return
            usual = sorted(gaps)[len(gaps) // 2]
            if usual > .8:
                self.message = "that didn't look like a pinch: try again"
                return
            self.set_sensitivity(max(.6, min(1.8, (usual + .15) / .35)))
            self.message = "calibrated to your pinch"

    def set_sensitivity(self, value: float) -> None:
        self.reader.sensitivity = max(.5, min(2.0, value))
        save_settings({"sensitivity": self.reader.sensitivity, "gestures": self.gestures.map})

    def map_gesture(self, gesture: str, action: str) -> bool:
        if gesture not in GESTURES or action not in ACTIONS:
            return False
        self.gestures.map[gesture] = action
        save_settings({"sensitivity": self.reader.sensitivity, "gestures": self.gestures.map})
        return True

    # ── mouse stands in for a hand: left = pinch, right = point (draw), middle = two fingers ──
    def _at(self, e, down):
        p = e.position()
        b = e.buttons()
        tool = "point" if b & Qt.MouseButton.RightButton else "two" if b & Qt.MouseButton.MiddleButton else \
            (self._mouse[3] if self._mouse and not down else "pinch")
        self._mouse = (p.x() / max(1, self.width()), p.y() / max(1, self.height()), down, tool)

    def mousePressEvent(self, e):
        self._at(e, True)
        self.tick()

    def mouseMoveEvent(self, e):
        self._at(e, bool(e.buttons()))

    def mouseReleaseEvent(self, e):
        self._at(e, False)
        self.tick()

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key.Key_Escape:
            self.close()
        elif Qt.Key.Key_1 <= k <= Qt.Key.Key_9 and k - Qt.Key.Key_1 < len(self.experiences):
            self.pick(self.experiences[k - Qt.Key.Key_1])
        elif k == Qt.Key.Key_Z:
            self.current.gesture("undo")
        elif k == Qt.Key.Key_S and hasattr(self.current, "table"):
            self.message = self.current.table.save()
        elif k == Qt.Key.Key_G:
            self.gestures_on = not self.gestures_on
            self.message = "gestures on" if self.gestures_on else "gestures off (pinching still works)"
        elif k == Qt.Key.Key_B:
            self.bloom.on, self.bloom.slow = not self.bloom.on, 0
            self.message = "glow on" if self.bloom.on else "glow off"
        elif k == Qt.Key.Key_C:
            self.calibrate()
        elif k in (Qt.Key.Key_Plus, Qt.Key.Key_Equal, Qt.Key.Key_Minus):
            self.set_sensitivity(self.reader.sensitivity + (-.1 if k == Qt.Key.Key_Minus else .1))
            self.message = f"pinch sensitivity {self.reader.sensitivity:.1f}"
        elif k == Qt.Key.Key_F:
            self.showNormal() if self.isFullScreen() else self.showFullScreen()
        else:
            super().keyPressEvent(e)

    # ── painting ──
    def paintEvent(self, _e):
        p = QPainter(self)
        try:
            self._draw(p)
        finally:
            p.end()                      # an unfinished painter would take the window down

    def _draw(self, p):
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()
        main, hot = QColor(C.PRI), QColor("#ffd166")
        p.fillRect(self.rect(), QColor("#03060a"))
        feed = self.feed
        if feed is not None and feed.frame is not None:
            rgb = feed.frame
            fh, fw = rgb.shape[:2]
            img = QImage(rgb.data, fw, fh, fw * 3, QImage.Format.Format_RGB888).mirrored(True, False)
            p.drawImage(QRectF(0, 0, W, H), img)         # stretched, so hands line up with the picture
            p.fillRect(self.rect(), QColor(2, 6, 12, 150))
        grid = QColor(main)
        grid.setAlpha(26)
        p.setPen(QPen(grid, 1))
        for i in range(1, 16):
            p.drawLine(QLineF(W * i / 16, 0, W * i / 16, H))
        for j in range(1, 9):
            p.drawLine(QLineF(0, H * j / 9, W, H * j / 9))
        t = time.monotonic()
        ring = QColor(main)
        ring.setAlpha(45)
        p.setPen(QPen(ring, 2))
        for r, speed, span in ((.46, 14, 70), (.5, -9, 40)):              # slow scanner arcs
            box = QRectF(W / 2 - r * H, H * .54 - r * H, 2 * r * H, 2 * r * H)
            for k in range(3):
                p.drawArc(box, int((t * speed + k * 120) * 16), span * 16)
        self._content(p, W, H, main)
        for b in ([] if self.capture else self.tabs):
            b.paint(p, W, H, main)
        self._paint_hands(p, W, H, main, hot)
        note = (feed.problem if feed is not None else "") or self.message or self.current.help
        lab_modules.base.text(p, W / 2, H - 14, note, hot if self.message else main, 9, W - 20)

    def _content(self, p, W, H, main):
        """The experience and its effects, shaken and made to glow."""
        started = time.monotonic()
        dx, dy = self.fx.offset(H)
        q = self.bloom.begin(W, H) if self.bloom.on else p
        try:
            q.save()
            q.translate(dx, dy)
            if self.fx.punch > .004:                 # a quick zoom toward a big hit
                fx, fy = self.fx.focus[0] * W, self.fx.focus[1] * H
                q.translate(fx, fy)
                q.scale(1 + self.fx.punch, 1 + self.fx.punch)
                q.translate(-fx, -fy)
            self.current.paint(q, W, H, main)
            self.fx.paint(q, W, H)
            q.restore()
        finally:
            if q is not p:
                q.end()
        if q is not p:
            self.bloom.end(p)
        if self.bloom.timed(time.monotonic() - started):
            self.message = "glow switched off to keep things smooth (press B to try again)"

    def _paint_hands(self, p, W, H, main, hot):
        feed = self.feed
        if feed is not None and feed.frame is not None:
            fh, fw = feed.frame.shape[:2]
            for hand in feed.found:
                pts = [QPointF((1 - x / fw) * W, y / fh * H) for x, y in hand["points"]]
                lines = [QLineF(pts[a], pts[b]) for bone in _BONES for a, b in zip(bone, bone[1:])]
                soft = QColor(main)
                soft.setAlpha(120)
                p.setPen(QPen(soft, 1.4))
                p.drawLines(lines)
        for h in self.hands:                     # what I think your hand is doing
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.setPen(QPen(hot if h.pinch else main, 2))
            r = 9 if h.pinch else 17
            p.drawEllipse(QPointF(h.x * W, h.y * H), r, r)
            lab_modules.base.text(p, h.x * W, h.y * H + 30, h.gesture.upper(), hot if h.pinch else main, 8, 90)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(main)
            for x, y in h.tips:
                p.drawEllipse(QPointF(x * W, y * H), 4, 4)
            p.setBrush(Qt.BrushStyle.NoBrush)
