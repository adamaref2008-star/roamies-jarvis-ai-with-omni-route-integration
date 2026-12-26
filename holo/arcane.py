"""Arcana and elements: this lab's own power system, acting on the shared world."""
from __future__ import annotations

import math
import threading

import numpy as np
from PyQt6.QtCore import QLineF, QPointF, Qt
from PyQt6.QtGui import QColor, QPen, QRadialGradient

from holo.base import Button, Experience, glow, text
from holo.spells import Spells
from holo.fx import light, lightning, seal
from holo.physics import REALMS, clean_realm

WELL, BURST, COMET, DOME = "#2fd6c3", "#ffb020", "#9dff6b", "#e8f4ff"

REALM_PROMPT = """You design a "realm": a visual and physical environment for a hand-controlled hologram lab.
Current realm: {current}
The owner asks: {what}
If they ask to change the current realm, keep everything they did not mention. Invent original places;
never recreate one from a film, game, comic or show. Reply with JSON only:
{{"name":"...","back":"#rrggbb dark","accent":"#rrggbb bright","gravity":-1.0..2.0,"bounce":0..0.98,
"drift":-0.001..0.001 (sideways wind),"motes":0..220,"bolts":0 or 1 (lightning)}}"""


def orb(p, x, y, r, colour):
    g = QRadialGradient(QPointF(x, y), max(1.0, r))
    for at, alpha in ((0, 255), (.3, 200), (1, 0)):
        c = QColor("#ffffff" if at == 0 else colour)
        c.setAlpha(alpha)
        g.setColorAt(at, c)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawEllipse(QPointF(x, y), r, r)
    p.setBrush(Qt.BrushStyle.NoBrush)


class Powered(Experience):
    """Common to the experiences that act on the shared world."""
    own_gestures = True                 # hand shapes mean powers here, not tool switching

    def frame(self, hands, aspect, now):
        self.world.aspect = aspect

    def speed(self, key, x, y, now) -> tuple[float, np.ndarray]:
        """How fast (heights per second) and where this point has been moving."""
        trail = [s for s in self.trails.get(key, []) if now - s[0] < .2] + [(now, x, y)]
        self.trails[key] = trail
        if len(trail) < 3 or trail[-1][0] - trail[0][0] < .05:
            return 0.0, np.array([x, y])
        dt = trail[-1][0] - trail[0][0]
        return math.hypot(x - trail[0][1], y - trail[0][2]) / dt, np.array([trail[0][1], trail[0][2]])


class Arcana(Powered):
    name, category, order = "Arcana", "Energy", -2
    help = "pinch = well · push palm = burst · two-hand stretch = comet · still palm = dome · two fists, open = realm"

    def __init__(self, lab=None):
        super().__init__(lab)
        self.trails: dict = {}
        self.sizes: dict = {}
        self.charge: dict = {}              # hand → tide well charge
        self.still: dict = {}
        self.point: dict = {}
        self.energy, self.power = 100.0, 1.0
        self.comet = self.shot = None
        self.fists = None                   # since when both hands have been fists
        self.shield = None
        self.slashes: list = []
        self.beams: list = []
        self.auras: list = []
        self.realm_index = 0
        row = [("Weaker", lambda: self._power(-.25)), ("Stronger", lambda: self._power(.25)),
               ("Next realm", self.next_realm), ("Leave realm", lambda: self.world.set_realm(REALMS[0])),
               ("Add objects", self.add), ("Clear", lambda: self.world.clear())]
        for i, (label, fn) in enumerate(row):
            self.buttons.append(Button(label, .22 + i * .112, .945, fn, w=.104))

    def _power(self, d):
        self.power = max(.5, min(2.0, self.power + d))
        self.say(f"intensity {int(self.power * 100)}%")

    def add(self):
        for i in range(4):
            self.world.spawn("block" if i % 2 else "ball", self.world.aspect * (.25 + i * .17), .25)

    def next_realm(self):
        self.realm_index = self.realm_index % (len(REALMS) - 1) + 1
        self.world.set_realm(REALMS[self.realm_index])
        self.say(f"realm: {REALMS[self.realm_index]['name']}")

    def design(self, what: str) -> None:
        """A new realm, or changes to this one, from a description."""
        self.say("shaping a realm…")

        def go():
            try:
                from core import gemini
                realm = clean_realm(gemini.as_json(REALM_PROMPT.format(current=self.world.realm, what=what[:300]),
                                                   tier=gemini.FAST, timeout_ms=45_000))
                if realm:
                    self.world.set_realm(realm)
                    self.say(f"realm: {realm['name']}")
                else:
                    self.say("that realm didn't take shape — ask again")
            except Exception as e:
                self.say(f"couldn't shape it: {e}")
        threading.Thread(target=go, daemon=True, name="holo-realm").start()

    def spend(self, amount) -> bool:
        if self.energy < amount:
            self.say("not enough energy — give it a moment")
            return False
        self.energy -= amount
        return True

    def hands(self, hands, aspect, now):
        self.frame(hands, aspect, now)
        world = self.world
        self.energy = min(100.0, self.energy + .45)
        self.auras, self.beams = [], []
        pos = {h.key: (h.x * aspect, h.y) for h in hands}
        pins = [h for h in hands if h.pinch]
        opens = [h for h in hands if h.gesture == "open"]
        live = set(pos)
        for store in (self.charge, self.still, self.point, self.sizes, self.trails):
            for k in [k for k in store if k not in live and str(k).split("/")[0] not in live]:
                store.pop(k)

        # Prism comet: pinch with both hands close together, draw them apart, let go
        if len(pins) == 2:
            a, b = (np.array(pos[h.key]) for h in pins)
            gap, mid = float(np.linalg.norm(a - b)), (a + b) / 2
            if self.comet is None and gap < .22:
                self.comet = {"charge": 0.0, "ends": (a, b), "mid": mid}
            if self.comet:
                self.comet.update(ends=(a, b), mid=mid, charge=max(self.comet["charge"], min(1.0, (gap - .15) / .6)))
        else:
            if self.comet and not pins and self.comet["charge"] > .4 and self.spend(40):
                self.fire(self.comet["mid"], self.comet["charge"])
            if not pins:
                self.comet = None

        # Tide well: charge by pinching, release to leave an attracting whirl
        if self.comet is None:
            for h in pins:
                self.charge[h.key] = min(1.0, self.charge.get(h.key, 0.0) + .022)
                self.auras.append((pos[h.key], self.charge[h.key], WELL))
        else:
            self.charge = {}
        for k in [k for k, v in self.charge.items() if k in live and k not in {h.key for h in pins}]:
            strength = self.charge.pop(k)
            if strength > .2 and self.spend(10 + 15 * strength):
                world.field("pull", *pos[k], .5 + .5 * strength, .0022 * (.5 + strength) * self.power, 110, WELL)
                self.play(45, .7, "bells")

        for h in opens:
            x, y = pos[h.key]
            fast, _from = self.speed(h.key, x, y, now)
            trail = [s for s in self.sizes.get(h.key, []) if now - s[0] < .7] + [(now, h.size)]
            self.sizes[h.key] = trail
            smallest = min(trail, key=lambda s: s[1])
            before = max((s[1] for s in trail if s[0] <= smallest[0]), default=h.size)
            # Sunburst: the palm moves away (smaller), then comes forward (bigger)
            if len(trail) > 5 and smallest[1] < before * .86 and h.size > smallest[1] * 1.25 and self.spend(22):
                world.blast(x, y, .045 * self.power, .7, BURST)
                for i in range(6):
                    a = i * math.tau / 6 + world.t
                    self.bolt((x / aspect, y), ((x + math.cos(a) * .45) / aspect, y + math.sin(a) * .45), BURST, 2.2)
                self.play(36, 1.0, "drum")
                self.sizes[h.key], self.still[h.key] = [], None
                continue
            # Mirror dome: a palm held still
            if fast < .12 and len(opens) == 1:
                self.still[h.key] = self.still.get(h.key) or now
            else:
                self.still[h.key] = None
        anchored = next((h for h in opens if self.still.get(h.key) and now - self.still[h.key] > .8), None)
        if anchored:
            self.shield = [np.array(pos[anchored.key]), .22]
        if self.shield and len(opens) == 2:
            a, b = (np.array(pos[h.key]) for h in opens)
            if np.linalg.norm((a + b) / 2 - self.shield[0]) < .4:
                self.shield = [(a + b) / 2, max(.18, float(np.linalg.norm(a - b)) / 2 + .08)]
        if any(h.gesture == "fist" for h in hands):
            self.shield = None
        if self.shield:
            world.field("mirror", *self.shield[0], self.shield[1], .02, 2, DOME)

        # a new realm: hold two fists, then open both hands
        fists = [h for h in hands if h.gesture == "fist"]
        if len(fists) == 2:
            self.fists = self.fists or now
            if now - self.fists > .8:
                self.auras += [(pos[h.key], 1.0, COMET) for h in fists]
        elif len(opens) == 2:
            if self.fists and now - self.fists > .8 and self.spend(30):
                self.next_realm()
            self.fists = None
        elif not fists and not opens:
            self.fists = None

        for h in hands:
            x, y = pos[h.key]
            if h.gesture == "two" and len(h.tips) > 2:           # slash
                fast, start = self.speed(f"{h.key}/two", h.tips[1][0] * aspect, h.tips[1][1], now)
                if fast > 1.3 and self.energy >= 6:
                    end = (h.tips[1][0] * aspect, h.tips[1][1])
                    self.energy -= 6
                    world.cut(start, end)
                    self.slashes.append([tuple(start), end, 9])
                    self.trails[f"{h.key}/two"] = []
            if h.gesture == "point" and len(h.tips) > 1:         # beam, after a moment
                self.point[h.key] = self.point.get(h.key) or now
                if now - self.point[h.key] > .5 and self.energy > 1:
                    base = np.mean([(tx * aspect, ty) for tx, ty in h.tips], axis=0)
                    aim = np.array([x, y]) - base
                    length = float(np.linalg.norm(aim))
                    if length > .02:
                        aim /= length
                        self.energy -= .9
                        end = np.array([x, y]) + aim * 2.0
                        self.beams.append(((x, y), tuple(end)))
                        for body in world.bodies:
                            d = body["p"] - (x, y)
                            if np.dot(d, aim) > 0 and abs(d[0] * aim[1] - d[1] * aim[0]) < body["r"] + .015:
                                body["v"] += aim * .004 * self.power
            else:
                self.point.pop(h.key, None)

        if self.shot:
            self.advance()
        world.step()
        for s in self.slashes:
            s[2] -= 1
        self.slashes = [s for s in self.slashes if s[2] > 0]

    def fire(self, at, charge):
        """A comet that sweeps objects along with it and bursts at the edge."""
        x = .0018 if at[0] < self.world.aspect / 2 else -.0018
        self.shot = {"p": np.array(at, float), "v": np.array([x * 12, -.008]), "r": .05 + .06 * charge * self.power}
        self.play(84, 1.0, "bells")

    def advance(self):
        s, world = self.shot, self.world
        s["p"] += s["v"]
        s["v"][1] += .00012
        world.field("pull", *s["p"], s["r"] * 5, .004, 1, COMET)
        self.sparks(s["p"][0] / world.aspect, s["p"][1], 6, COMET, speed=.006, size=.01, spread=s["r"] * .5)
        x, y = s["p"]
        if not (0 < x < world.aspect and 0 < y < .9):
            self.shot = None
            x, y = min(world.aspect, max(0, x)), min(.9, max(0, y))
            world.blast(x, y, .04, .7, COMET)
            self.boom(x / world.aspect, y, COMET, 1.6)

    def paint(self, p, W, H_, main):
        world = self.world
        world.paint_back(p, W, H_)
        world.paint(p, W, H_)
        to = lambda v: QPointF(float(v[0]) * H_, float(v[1]) * H_)
        rng = np.random.default_rng(int(world.t * 997) % (1 << 30))   # bolts flicker
        for at, strength, colour in self.auras:
            seal(p, at[0] * H_, at[1] * H_, H_ * (.06 + .11 * strength), colour, world.t * 2.2, .3 + .7 * strength)
            orb(p, at[0] * H_, at[1] * H_, H_ * (.03 + .08 * strength), colour)
            for i in range(10):
                a = world.t * (3 + i % 3) + i * .63
                r = H_ * (.05 + .06 * strength)
                p.setPen(QPen(QColor(colour), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.drawPoint(QPointF(at[0] * H_ + math.cos(a) * r, at[1] * H_ + math.sin(a) * r * .6))
        if self.comet:
            a, b = self.comet["ends"]
            glow(p, [QLineF(to(a), to(b))], COMET, 2 + 4 * self.comet["charge"])
            m = self.comet["mid"]
            seal(p, m[0] * H_, m[1] * H_, H_ * (.08 + .14 * self.comet["charge"]), COMET, -world.t * 2.5)
            for end in (a, b):
                lightning(p, rng, (end[0] * H_, end[1] * H_), (m[0] * H_, m[1] * H_), COMET, 1.2)
            orb(p, m[0] * H_, m[1] * H_, H_ * (.04 + .07 * self.comet["charge"]), COMET)
        if self.shot:
            x, y = self.shot["p"]
            for k in range(6):
                orb(p, (x - self.shot["v"][0] * k * 3) * H_, (y - self.shot["v"][1] * k * 3) * H_,
                    self.shot["r"] * H_ * (1.6 - k * .22), COMET)
        if self.shield:                                   # a faceted mirror dome
            (x, y), r = self.shield
            seal(p, x * H_, y * H_, r * H_, DOME, world.t * .7, .8)
            for k, sides in ((1.0, 8), (.7, 5)):
                pts = [QPointF((x + math.cos(world.t * (.6 if k == 1 else -.9) + i / sides * 6.2832) * r * k) * H_,
                               (y + math.sin(world.t * (.6 if k == 1 else -.9) + i / sides * 6.2832) * r * k) * H_)
                       for i in range(sides + 1)]
                glow(p, [QLineF(u, v) for u, v in zip(pts, pts[1:])], DOME, 1.2)
        for a, b in self.beams:
            start, end = to(a), to(b)
            glow(p, [QLineF(start, end)], "#7de8ff", 5 + 3 * abs(math.sin(world.t * 23)))
            lightning(p, rng, (start.x(), start.y()), (end.x(), end.y()), "#7de8ff", .9)
            seal(p, start.x(), start.y(), H_ * .045, "#7de8ff", world.t * 5)
            light(p, start.x(), start.y(), H_ * .09, "#7de8ff", .8)
        for a, b, life in self.slashes:
            glow(p, [QLineF(to(a), to(b))], "#ffffff", life * .8)
        for b in self.buttons:
            b.paint(p, W, H_, main)
        p.fillRect(int(W * .36), int(H_ * .125), int(W * .28 * self.energy / 100), 9, QColor(COMET))
        text(p, W / 2, H_ * .16, f"energy {int(self.energy)} · {world.realm['name']}",
             world.realm["accent"], 10, 500)


# name → (colour, sound midi, sound kind)
ELEMENTS = {"Fire": ("#ff7a30", 50, "synth"), "Ice": ("#bfefff", 88, "bells"), "Storm": ("#c9b6ff", 40, "synth"),
            "Water": ("#3aa8ff", 60, "organ"), "Wind": ("#c8ffe9", 67, "organ"), "Earth": ("#b98d63", 36, "drum"),
            "Shadow": ("#8a4dff", 33, "bells"), "Light": ("#fff6b0", 79, "bells"), "Gravity": ("#ff8ad8", 45, "piano"),
            "Plasma": ("#4dffd2", 55, "guitar")}


_ORDER = list(ELEMENTS)
# what two elements make together, listed in the order of ELEMENTS
_MIXES = (
    "Steam|Firestorm lightning|Scalding mist|Wildfire|Magma|Hellflame|Sunfire|Meteor core|Solar plasma",
    "Frozen lightning|Glacier|Blizzard|Permafrost|Black frost|Aurora|Zero mass|Cryo plasma",
    "Electric sea|Thunder cyclone|Magnet rock|Dark thunder|Holy bolt|Ion storm|Ball lightning",
    "Typhoon|Mudslide|Abyss|Rainbow spray|Floating sea|Ion tide",
    "Sandstorm|Night gale|Halo wind|Zero-g cyclone|Jet stream",
    "Obsidian|Crystal|Asteroid belt|Molten glass",
    "Eclipse|Black hole|Void fire",
    "Light bend|Star beam",
    "Neutron orb",
)
MIXES = {(_ORDER[i], _ORDER[i + 1 + j]): name
         for i, row in enumerate(_MIXES) for j, name in enumerate(row.split("|"))}


def mix_name(a: str, b: str) -> str:
    key = tuple(sorted((a, b), key=_ORDER.index))
    return MIXES[key]


class Elements(Powered):
    name, category, order = "Elements", "Energy", -1
    help = "pinch to charge, flick and let go to throw · open palm = spray · both hands together = merge"

    def __init__(self, lab=None):
        super().__init__(lab)
        self.element = "Fire"
        self.second = None              # the element being mixed in
        self.mixing = False
        self.pulse = 0
        self.specks: list = []               # [x, y, vx, vy, life, colour]
        self.arcs: list = []
        self.cool = 0
        self.rng = np.random.default_rng(6)
        self.spells = Spells()
        for i, n in enumerate(ELEMENTS):
            self.buttons.append(Button(n, .055 if i < 5 else .945, .22 + (i % 5) * .12,
                                       lambda n=n: self.choose(n), w=.085, h=.08,
                                       colour=ELEMENTS[n][0], on=lambda n=n: n in (self.element, self.second)))
        self.buttons.append(Button("Mix two", .26, .945, self.toggle_mix, w=.13, on=lambda: self.mixing,
                                   colour="#ffd166"))
        self.buttons.append(Button("Add objects", .42, .945,
                                   lambda: [self.world.spawn(x=self.world.aspect * (.3 + i * .14), y=.25)
                                            for i in range(4)], w=.13))
        self.buttons.append(Button("Clear", .58, .945, lambda: (self.world.clear(), self.spells.clear()), w=.1))

    def toggle_mix(self):
        self.mixing, self.second = not self.mixing, None
        self.say("now pick a second element" if self.mixing else "one element")

    def choose(self, name):
        if self.mixing and name != self.element:
            self.second = name
            self.say(f"{self.element} + {name} = {mix_name(self.element, name)}!")
        else:
            self.element, self.second = name, None

    def blend(self, x, y, wide):
        """Both elements at once, plus a burst that belongs to the mixture."""
        first, second = self.element, self.second
        for name in (first, second):
            self.element = name
            self.cast(x, y, wide)
        self.element = first
        w = self.world
        ax = x / w.aspect
        for name in (first, second):
            self.sparks(ax, y, 3, ELEMENTS[name][0], speed=.014, up=.004, size=.018)
        self.pulse -= 1
        if self.pulse > 0:
            return
        self.pulse = 26
        pair = {first, second}
        power = .05 if pair & {"Fire", "Storm", "Plasma", "Earth"} else .025
        w.blast(x, y, power, .5 if wide else .35, ELEMENTS[second][0],
                breaking=bool(pair & {"Fire", "Storm"}) and bool(pair & {"Earth", "Plasma", "Wind"}))
        self.boom(ax, y, ELEMENTS[first][0], 1.0, sound=False)
        if "Ice" in pair:
            for b in w.bodies:
                if np.linalg.norm(b["p"] - (x, y)) < .4:
                    b["frozen"] = max(b["frozen"], 60)

    def gesture(self, action):
        names = list(ELEMENTS)
        if action in ("next_tool", "previous_tool"):
            self.element = names[(names.index(self.element) + (1 if action == "next_tool" else -1)) % len(names)]

    def specks_at(self, x, y, n, spread, up, colour):
        for _ in range(n):
            a, v = self.rng.random() * 6.283, self.rng.random() * spread
            self.specks.append([x, y, math.cos(a) * v, math.sin(a) * v - up, 1.0, colour])
        self.specks = self.specks[-500:]

    def cast(self, x, y, wide=False):
        """Do what the chosen element does at (x, y)."""
        w, name = self.world, self.element
        reach = .3 if wide else .16
        colour = ELEMENTS[name][0]
        near = [b for b in w.bodies if np.linalg.norm(b["p"] - (x, y)) < reach + b["r"]]
        if name == "Fire":
            self.specks_at(x, y, 9, .006, .008, colour)
            for b in near:
                if b["kind"] != "shard" and self.rng.random() < .03:
                    w.shatter(b)
        elif name == "Ice":
            self.specks_at(x, y, 5, .008, 0, colour)
            for b in near:
                b["frozen"], b["v"] = 150, np.zeros(2)
        elif name == "Storm":
            others = sorted(w.bodies, key=lambda b: np.linalg.norm(b["p"] - (x, y)))[:5 if wide else 3]
            at = (x, y)
            for b in others:
                self.arcs.append((at, tuple(b["p"]), colour))
                b["v"] += self.rng.normal(0, .01, 2)
                b["frozen"] = 0
                at = tuple(b["p"])
        elif name == "Water":
            self.specks_at(x, y, 8, .004, -.006, colour)
            for b in w.bodies:
                if abs(b["p"][0] - x) < reach and b["p"][1] > y:
                    b["v"] += (.0005 * np.sign(b["p"][0] - x), .0022)
        elif name == "Wind":
            self.specks_at(x, y, 5, .016, 0, colour)
            w.field("pull", x, y, reach * 2.6, .0016, 2, colour)
            w.field("lift", x, y, reach * 2.6, .0009, 2, colour)
        elif name == "Earth":
            if self.cool <= 0:
                w.spawn("rock", x, max(y, .55), vy=-.022)
                self.specks_at(x, .88, 14, .006, .004, colour)
                self.cool = 14
        elif name == "Shadow":
            w.field("pull", x, y, reach * 3, .0015, 2, colour)
            self.specks_at(x, y, 4, .004, 0, colour)
            for b in near:
                b["r"] *= .97
                if b["r"] < .012:
                    w.bodies = [o for o in w.bodies if o is not b]
        elif name == "Light":
            self.arcs.append(((x, 0.0), (x, .9), colour))
            for b in w.bodies:
                if abs(b["p"][0] - x) < b["r"] + .04:
                    b["v"][1] -= .003
                    b["frozen"] = 0
        elif name == "Gravity":
            w.field("lift", x, y, reach * 2.4, .0004, 2, colour)
        elif name == "Plasma":
            if self.cool <= 0:
                a = self.rng.random() * 6.283
                w.spawn("ball", x, y, r=.025, colour=colour, vx=math.cos(a) * .02, vy=math.sin(a) * .02, life=110)
                self.cool = 6

    def _set_off(self, x, y, size, names):
        """A thrown or released spell going off at (x, y)."""
        w, kept = self.world, self.element
        for name in names:
            self.element, self.cool = name, 0
            self.cast(x, y, wide=True)
        self.element = kept
        colour = ELEMENTS[names[0]][0]
        breaking = size > 2.4 or bool(set(names) & {"Fire", "Storm", "Earth", "Plasma"}) and size > 1.6
        if set(names) != {"Ice"}:
            w.blast(x, y, .018 * size, .14 + .09 * size, colour, breaking=breaking)
        ax = x / w.aspect
        self.boom(ax, y, colour, min(1.8, .35 * size + .2))
        for name in names:
            self.sparks(ax, y, int(8 * size), ELEMENTS[name][0], speed=.008 + .004 * size, size=.011)

    def hands(self, hands, aspect, now):
        self.frame(hands, aspect, now)
        self.cool -= 1
        self.arcs = []
        names = (self.element, self.second) if self.second else (self.element,)
        bursts, sprays = self.spells.update(hands, aspect, now, names, self.world.bodies)
        for burst in bursts:
            self._set_off(*burst)
        for x, y, dx, dy, name in sprays:            # the stream does the element's work at its tip
            kept, self.element = self.element, name
            self.cast(x + dx * .2, y + dy * .2)
            self.element = kept
        if (sprays or self.spells.merged) and int(now * 6) != getattr(self, "_beat", None):
            self._beat = int(now * 6)
            _c, midi, kind = ELEMENTS[self.element]
            self.play(midi, .25, kind)
        for s in self.specks:
            s[0] += s[2]
            s[1] += s[3]
            s[4] -= .035
        self.specks = [s for s in self.specks if s[4] > 0]
        self.world.step()

    def close(self):
        self.spells.clear()

    def paint(self, p, W, H_, main):
        world = self.world
        world.paint_back(p, W, H_)
        world.paint(p, W, H_)
        for x, y, _vx, _vy, life, colour in self.specks:
            c = QColor(colour)
            c.setAlpha(int(230 * life))
            p.setPen(QPen(c, 3 + 7 * life, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            p.drawPoint(QPointF(x * H_, y * H_))
        for a, b, colour in self.arcs:
            lightning(p, self.rng, (a[0] * H_, a[1] * H_), (b[0] * H_, b[1] * H_), colour, 1.8)
        names = (self.element, self.second) if self.second else (self.element,)
        self.spells.paint(p, H_, names, {k: v[0] for k, v in ELEMENTS.items()})
        for b in self.buttons:
            b.paint(p, W, H_, main)
        title = f"{mix_name(self.element, self.second)}  ({self.element} + {self.second})" if self.second else self.element
        text(p, W / 2, H_ * .15, title, ELEMENTS[self.second or self.element][0], 14, 600)


class Sandbox(Powered):
    """Everything at once: the same world, with every basic tool."""
    name, category, order = "God mode", "Playground", -1
    help = "choose a tool at the bottom, pinch to use it · grab throws · what you build here stays for powers"
    TOOLS = ("Grab", "Ball", "Block", "Core", "Attract", "Repel", "Float", "Freeze", "Explode")

    def __init__(self, lab=None):
        super().__init__(lab)
        self.tool = "Grab"
        self.pinched: set = set()
        for i, t in enumerate(self.TOOLS):
            self.buttons.append(Button(t, .06 + i * .083, .945, lambda t=t: setattr(self, "tool", t), w=.077,
                                       on=lambda t=t: self.tool == t))
        self.buttons.append(Button("Gravity", .84, .945, self.toggle_gravity, w=.077,
                                   on=lambda: self.world.gravity_on, colour="#7dffa0"))
        self.buttons.append(Button("Time", .923, .945, self.cycle_time, w=.077, colour="#7dffa0"))
        self.buttons.append(Button("Clear", .923, .2, lambda: self.world.clear(), w=.077))

    def toggle_gravity(self):
        self.world.gravity_on = not self.world.gravity_on

    def cycle_time(self):
        self.world.time = {1.0: .3, .3: 0.0, 0.0: 1.0}.get(self.world.time, 1.0)
        self.say({1.0: "normal time", .3: "slow motion", 0.0: "time frozen"}[self.world.time])

    def gesture(self, action):
        if action in ("next_tool", "previous_tool"):
            i = self.TOOLS.index(self.tool) + (1 if action == "next_tool" else -1)
            self.tool = self.TOOLS[i % len(self.TOOLS)]

    def command(self, what: str) -> None:
        """A spoken request: ball, block, core, explode, float, gravity, freeze, slow, normal, clear."""
        w, mid = self.world, self.world.aspect / 2
        what = what.strip().lower()
        if what in ("ball", "block", "core"):
            w.spawn(what, mid, .3)
        elif what == "explode":
            w.blast(mid, .6, .05, 1.2, "#ffd166", breaking=True)
        elif what == "float":
            w.gravity_on = False
            for b in w.bodies:
                b["v"][1] -= .008
        elif what == "gravity":
            w.gravity_on = True
        elif what in ("freeze", "slow", "normal"):
            w.time = {"freeze": 0.0, "slow": .3, "normal": 1.0}[what]
        elif what == "clear":
            w.clear()
        else:
            self.say(f"I don't know '{what}' here")

    def use(self, x, y, first):
        w = self.world
        if self.tool in ("Ball", "Block", "Core") and first:
            w.spawn(self.tool.lower(), x, y)
        elif self.tool == "Attract":
            w.field("pull", x, y, .7, .0022, 2, WELL)
        elif self.tool == "Repel":
            w.field("push", x, y, .5, .004, 2, BURST)
        elif self.tool == "Float":
            w.field("lift", x, y, .35, .0007, 2, COMET)
        elif self.tool == "Freeze":
            for b in w.bodies:
                if np.linalg.norm(b["p"] - (x, y)) < .18:
                    b["frozen"], b["v"] = 200, np.zeros(2)
        elif self.tool == "Explode" and first:
            w.blast(x, y, .05, .6, "#ffd166", breaking=True)
            self.play(36, 1.0, "drum")

    def hands(self, hands, aspect, now):
        self.frame(hands, aspect, now)
        if self.tool == "Grab":
            self.world.grab(hands)
        else:
            self.world.held = {}
            for h in hands:
                if h.pinch:
                    self.use(h.x * aspect, h.y, h.key not in self.pinched)
        self.pinched = {h.key for h in hands if h.pinch}
        self.world.step()

    def paint(self, p, W, H_, main):
        self.world.paint_back(p, W, H_)
        self.world.paint(p, W, H_)
        for b in self.buttons:
            b.paint(p, W, H_, main)
        state = {1.0: "", .3: " · slow motion", 0.0: " · time frozen"}[self.world.time]
        text(p, W / 2, H_ * .15, f"{self.tool} · {len(self.world.bodies)} objects{state}", main, 11, 500)
