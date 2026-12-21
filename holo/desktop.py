"""Control: your hands drive the real PC. Nothing is touched until you press Start."""
from __future__ import annotations

import math

from PyQt6.QtCore import QLineF

from holo.base import Button, Experience, glow, text
from holo.create import tidy


def _gui():
    import pyautogui
    return pyautogui


class AirMouse(Experience):
    name, category, order = "Air mouse", "Control", 0
    help = "press Start · index finger moves the cursor · pinch = click or drag · two fingers = scroll · fist = stop"

    def __init__(self, lab=None, gui=None):
        super().__init__(lab)
        self.gui = gui
        self.on, self.down = False, False
        self.fist_since = self.scroll_y = None
        self.buttons = [Button("Start", .5, .45, self.start, w=.2, h=.16)]

    def start(self):
        try:
            self.gui = self.gui or _gui()
        except Exception as e:
            self.say(f"can't control the mouse: {e}")
            return
        self.on = True
        if self.lab is not None:
            self.lab.capture_hands(True)          # small window on top; tabs ignore you
        self.say("you're driving — hold a fist to stop")

    def stop(self):
        if self.down:
            self.gui.mouseUp(_pause=False)
        self.down = False
        if self.on:
            self.on = False
            if self.lab is not None:
                self.lab.capture_hands(False)
            self.say("air mouse stopped")

    close = stop

    def update(self, hands, aspect, now):
        if not self.on:
            return super().update(hands, aspect, now)
        hands = [h for h in hands if h.key != "mouse"]      # the real mouse must not steer itself
        try:
            self.drive(hands, now)
        except Exception as e:                             # includes the corner fail-safe
            self.say(f"stopped: {e}")
            self.down = False
            self.stop()

    def drive(self, hands, now):
        if not hands:
            if self.down:
                self.gui.mouseUp(_pause=False)
                self.down = False
            self.fist_since = self.scroll_y = None
            return
        h = hands[0]
        if h.gesture == "fist":
            self.fist_since = self.fist_since or now
            if now - self.fist_since > .7:
                self.stop()
            return
        self.fist_since = None
        if h.gesture == "two":
            if self.scroll_y is not None and abs(h.y - self.scroll_y) > .012:
                self.gui.scroll(int((self.scroll_y - h.y) * 2400), _pause=False)
                self.scroll_y = h.y
            self.scroll_y = h.y if self.scroll_y is None else self.scroll_y
            return
        self.scroll_y = None
        if h.gesture not in ("point", "pinch"):
            if self.down:
                self.gui.mouseUp(_pause=False)
                self.down = False
            return
        W, Hh = self.gui.size()
        px = min(.995, max(.005, (h.x - .18) / .64))        # the middle of the picture covers the screen
        py = min(.995, max(.005, (h.y - .18) / .6))
        self.gui.moveTo(int(px * W), int(py * Hh), _pause=False)
        if h.pinch and not self.down:
            self.gui.mouseDown(_pause=False)
            self.down = True
        elif not h.pinch and self.down:
            self.gui.mouseUp(_pause=False)
            self.down = False

    def paint(self, p, W, H_, main):
        if not self.on:
            super().paint(p, W, H_, main)
        else:
            text(p, W / 2, H_ * .1, "DRIVING — hold a fist to stop", "#ffd166", 14, 600)


class Knob(Experience):
    name, category, order = "Volume & slides", "Control", 2
    help = "pinch and turn your wrist = volume · swipe an open palm = next / previous slide"

    def __init__(self, lab=None, gui=None):
        super().__init__(lab)
        self.gui = gui
        self.rolls: dict = {}
        self.angle = 0.0

    def press(self, key):
        try:
            self.gui = self.gui or _gui()
            self.gui.press(key, _pause=False)
        except Exception as e:
            self.say(f"couldn't: {e}")

    def gesture(self, action):
        if action in ("next_tool", "previous_tool"):
            self.press("right" if action == "next_tool" else "left")
            self.say("next slide" if action == "next_tool" else "previous slide")

    def hands(self, hands, aspect, now):
        live = {h.key: h for h in hands if h.pinch}
        self.rolls = {k: v for k, v in self.rolls.items() if k in live}
        for k, h in live.items():
            last = self.rolls.setdefault(k, h.roll)
            turn = h.roll - last
            if abs(turn) > .16:
                up = turn < 0                         # clockwise as you see it = louder
                self.press("volumeup" if up else "volumedown")
                self.say("louder" if up else "quieter")
                self.angle += .3 if up else -.3
                self.rolls[k] = h.roll

    def paint(self, p, W, H_, main):
        cx, cy, r = W / 2, H_ * .52, H_ * .2
        ring = [(cx + r * math.cos(i / 40 * 6.283), cy + r * math.sin(i / 40 * 6.283)) for i in range(41)]
        glow(p, [QLineF(*a, *b) for a, b in zip(ring, ring[1:])], main, 2)
        glow(p, [QLineF(cx, cy, cx + r * math.sin(self.angle), cy - r * math.cos(self.angle))], "#ffd166", 4)
        super().paint(p, W, H_, main)


SYMBOLS = {"circle": "chrome", "triangle": "spotify", "square": "notepad"}


class Launcher(Experience):
    name, category, order = "Symbol launcher", "Control", 3
    help = "draw a circle, triangle or square with your index finger to open an app"

    def __init__(self, lab=None, opener=None):
        super().__init__(lab)
        self.opener = opener or self._open
        self.stroke: list = []
        self.symbols = dict(SYMBOLS)

    @staticmethod
    def _open(app):
        from actions.open_app import open_app
        open_app({"app_name": app})

    def hands(self, hands, aspect, now):
        point = next((h for h in hands if h.gesture == "point"), None)
        if point:
            self.stroke = (self.stroke + [(point.x, point.y)])[-120:]
            return
        stroke, self.stroke = self.stroke, []
        found = tidy(stroke, aspect) if len(stroke) > 14 else None
        app = self.symbols.get(found[0]) if found else None
        if app:
            self.say(f"{found[0]} → opening {app}")
            try:
                self.opener(app)
            except Exception as e:
                self.say(f"couldn't open {app}: {e}")

    def paint(self, p, W, H_, main):
        if len(self.stroke) > 1:
            glow(p, [QLineF(a[0] * W, a[1] * H_, b[0] * W, b[1] * H_) for a, b in zip(self.stroke, self.stroke[1:])],
                 "#ffd166", 3)
        for i, (shape, app) in enumerate(self.symbols.items()):
            text(p, W * (.3 + i * .2), H_ * .85, f"{shape} → {app}", main, 12)
