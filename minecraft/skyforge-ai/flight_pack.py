"""The flight moves, as a resource pack that ships inside the mod.

Every move is one Bedrock-style animation that Player Animator plays (and Blockbench opens). Run `python3 flight_pack.py out/`
to write the pack on its own; merge.py puts the same files in the jar. Both legs get the same keys and lean in on each other until the boots
touch, and the hands stay beside the hips: only stopping, falling and landing open the arms.
Angles below are in radians for limbs (pitch, yaw, roll) and degrees for the body (tilt forward, lean right); sink is in blocks.
"""
import json, math

HOME = "resourcepacks/flight_animations/"
SIGNS = {"right_arm": (1, 1, 1), "left_arm": (1, 1, 1), "right_leg": (1, 1, 1), "left_leg": (1, 1, 1), "head": (1, 1, 1), "body": (1, 1, 1)}


NEAR = .02, .075                                           # one foot a hair ahead, so the boots never fight over the same spot; both leaning in


def hands(p, ra, la):
    """The same move with the arms somewhere else."""
    return {**p, "right_arm": ra, "left_arm": la}


def pose(ra=(0, 0, 0), la=(0, 0, 0), legs=(0, 0), head=0.0, tilt=0.0, lean=0.0, sink=0.0, knee=None, close=True):
    left = legs if knee is None else knee                  # only a landing puts one foot ahead of the other
    legs, left = ((legs[0] + NEAR[0], legs[1] - NEAR[1]), (left[0] - NEAR[0], left[1] + NEAR[1])) if close and knee is None else (legs, left)
    return {"right_arm": ra, "left_arm": la, "right_leg": (legs[0], 0, legs[1]), "left_leg": (left[0], 0, left[1]), "head": (head, 0, 0),
            "body": (tilt, 0, lean), "sink": sink}


def both(x, out, yaw=0.0):
    return {"ra": (x, yaw, out), "la": (x, -yaw, -out)}


def flip(p):
    m = lambda v: (v[0], -v[1], -v[2])
    return {"right_arm": m(p["left_arm"]), "left_arm": m(p["right_arm"]), "right_leg": m(p["left_leg"]), "left_leg": m(p["right_leg"]),
            "head": m(p["head"]), "body": m(p["body"]), "sink": p["sink"]}


def loop(ticks, make, steps=16):
    """Keys sampled round a cycle; make gets the angle."""
    return True, [(ticks * i / steps, make(math.tau * (i % steps) / steps)) for i in range(steps + 1)]


def blend(p, f):
    """The same sum over every number of several poses."""
    return {k: f([q[k] for q in p]) if k == "sink" else tuple(f(list(v)) for v in zip(*(q[k] for q in p))) for k in p[0]}


def once(*keys):
    """One curve through all the keys, a sample every tick: it never halts at a key on the way."""
    out = []
    for t in range(keys[-1][0] + 1):
        i = max(k for k in range(len(keys) - 1) if keys[k][0] <= t)
        (t0, p0), (t1, p1) = keys[i], keys[i + 1]
        (tb, before), (ta, after) = keys[max(0, i - 1)], keys[min(len(keys) - 1, i + 2)]
        k, long = (t - t0) / (t1 - t0), t1 - t0
        def curve(v):
            b, x, y, a = v
            into = 0 if i == 0 else (y - b) / (t1 - tb) * long
            away = 0 if i + 2 == len(keys) else (a - x) / (ta - t0) * long
            return (2 * k**3 - 3 * k**2 + 1) * x + (k**3 - 2 * k**2 + k) * into + (3 * k**2 - 2 * k**3) * y + (k**3 - k**2) * away
        out.append((t, blend([before, p0, p1, after], curve)))
    return False, out


s, c = math.sin, math.cos
def arms(x=.05, out=.04, sway=0.0):
    """Both hands on the hips. Sway swings them opposite ways, just enough to look alive."""
    return (x + sway, 0, out), (x - sway, 0, -out)


# One slow wave runs through every loop from the chest down: the body leads, the hands follow, the feet come last.
MOVES = {
    # hanging on the jets, as calm as treading water
    "hover": loop(96, lambda a: pose(*arms(.06 + s(a - .7) * .025, .06 + c(a - .7) * .015), (.02 + s(a - 1.5) * .045, s(a - 1.2) * .012), .03, 2 + s(a) * 1.6, c(a) * 1.4, s(a + .6) * .05)),
    # leaning into it, the back long and the feet trailing
    "glide": loop(80, lambda a: pose(*arms(.13 + s(a - .7) * .02, .06), (.13 + s(a - 1.5) * .035, 0), -.72, 50 + s(a) * 1.6, c(a) * 1.6, s(a + .6) * .025)),
    # sitting back on the jets: knees lead, open palms beside the hips push
    "back": loop(80, lambda a: pose(*arms(-.34 + s(a - .7) * .025, .16), (-.36 + s(a - 1.5) * .035, 0), .22, -19 + s(a) * 1.4, c(a) * 1.4, s(a + .6) * .025)),
    "side_right": loop(80, lambda a: pose((.02, 0, .13 + s(a - .7) * .015), (.1, 0, -.04), (.05 + s(a - 1.5) * .03, -.1), .02, 5, 24 + s(a) * 1.4, s(a + .6) * .025)),
    # rising like a pin, chin up; coming down with the hands a little wide to steady it
    "rise": loop(64, lambda a: pose(*arms(.03, .02 + s(a) * .008), (.05 + s(a - 1.5) * .015, 0), -.42, 3, c(a) * 1.2, .02)),
    "descend": loop(64, lambda a: pose(*arms(-.06, .2 + s(a) * .02), (-.14 + s(a - 1.5) * .03, 0), .36, -5, c(a) * 1.6, 0)),
    "turn_right": loop(64, lambda a: pose((.17, 0, .05), (-.02, 0, -.1), (.06 + s(a - 1.5) * .02, -.09), 0, 6, 22 + s(a), 0)),
    # flat out: one line from helmet to boots, with only a breath in it
    "cruise": loop(56, lambda a: pose(*arms(.05 + s(a - .7) * .008, .025), (.045 + s(a - 1.5) * .014, 0), -1.18, 90 + s(a) * .8, c(a) * 1.2, 0)),
    "needle": loop(80, lambda a: pose(*arms(.09, -.02), (.02, 0), -1.38, 90, s(a) * 5, 0)),
    # pulling round a corner: rolled over, back arched, the feet drawn along inside the curve
    "bank_right": loop(56, lambda a: pose((.12, 0, .05), (.02, 0, -.06), (-.1 + s(a - 1.5) * .015, 0), -1.28, 93, 58 + s(a) * 1.2, 0)),
    # a breath down, then up in one pull with the body stringing out behind the chest
    "liftoff": once((0, pose(legs=(0, 0))), (4, pose(*arms(.3, .16), (-.3, 0), .28, 11, 0, -.17)), (9, pose(*arms(.12, .05), (.1, 0), -.5, -3, 0, .08)), (15, pose(*arms(.05, .04), (.09, 0), -.25, 2, 0, .06)), (22, pose(*arms(.06, .06), (.02, 0), .03, 2))),
    # drawing in, then opening out into the straight line
    "surge": once((0, pose(*arms(.1, .05), (.05, 0), -.5, 40)), (5, pose(*arms(-.22, .06), (-.3, 0), -.3, 46, 0, -.04)), (11, pose(*arms(.26, .1), (.17, 0), -1.25, 93, 0, .02)), (18, pose(*arms(.05, .025), (.045, 0), -1.18, 90))),
    # stopping: the chest comes up, the feet sweep through underneath, the hands open to catch the air
    "flare": once((0, pose(*arms(.05, .03), (.05, 0), -1.1, 86)), (7, pose(*arms(-.42, .42), (-.4, 0), .1, 4, 0, .02)), (12, pose(*arms(-.5, .4), (-.46, 0), .34, -24, 0, .03)), (19, pose(*arms(-.12, .16), (-.06, 0), .1, -3)), (28, pose(*arms(.06, .06), (.02, 0), .03, 2))),
    "airbrake": loop(48, lambda a: pose(*arms(-.44 + s(a) * .02, .34), (-.42 + s(a - 1.5) * .02, 0), .34, -25 + s(a), 0, 0)),
    # jets off
    "freefall": loop(48, lambda a: pose((-.15 + s(a) * .06, 0, .5), (-.15 - s(a) * .06, 0, -.5), (-.14 + c(a) * .04, 0), .3, 6, s(a) * 3)),
    # setting down: ankles, knees, and up. Short, so walking on never has to wait for it
    "touchdown": once((0, pose(*arms(-.05, .14), (-.12, 0), .24, -3)), (4, pose(*arms(.2, .16), (-.3, 0), .24, 9, 0, -.12)), (12, pose(close=False))),
    "touchdown_hard": once((0, pose(*arms(-.2, .4), (-.25, 0), .3, 4)), (4, pose((-.55, 0, .14), (.7, 0, -.42), (-.98, .08), .42, 20, 0, -.34, knee=(.95, -.08))), (9, pose((-.5, 0, .14), (.62, 0, -.4), (-.92, .08), .3, 18, 0, -.31, knee=(.9, -.08))), (18, pose(close=False))),
    # left alone for a while
    "idle_recline": loop(96, lambda a: pose(*arms(-.1 + s(a) * .015, .09), (-.27 + s(a - 1.5) * .03, 0), .12, -15 + s(a), c(a) * 3, s(a + .6) * .05)),
    "idle_drift": loop(96, lambda a: pose(*arms(.08, .07 + s(a) * .01), (.08 + s(a - 1.5) * .03, 0), .16, 9 + s(a), 9 * c(a), s(a + .6) * .05)),
}
for name in ("side", "turn", "bank"):
    again, keys = MOVES[name + "_right"]
    MOVES[name + "_left"] = again, [(t, flip(p)) for t, p in keys]


# Setting down on purpose. Short enough to like, and walking off ends any of them.
STAND = pose(close=False)
MOVES.update({
    # the ground is coming: feet reach for it, hands spread to feel the air
    "approach": loop(40, lambda a: pose(*arms(-.12, .34 + s(a) * .02), (-.3, 0), .42, -9 + s(a), 0, 0)),
    "stand": loop(40, lambda a: STAND),
    "land_step": once((0, pose(*arms(-.1, .3), (-.28, 0), .36, -7)), (5, pose(*arms(.42, .42), (-.72, .02), .4, 24, 0, -.3)), (9, pose(*arms(.36, .36), (-.6, .02), .2, 19, 0, -.24)), (18, STAND)),
    "land_feather": once((0, pose(*arms(-.15, .45), (.1, 0), .3, -4, 0, .22)), (8, pose(*arms(-.05, .62), (.16, 0), .25, 0, 0, .15)), (16, pose(*arms(.05, .34), (-.1, 0), .2, 4, 0, -.03)), (26, STAND)),
    # down on one knee behind a fist, a beat to look up, and up
    "land_point": once((0, pose((-.5, 0, .4), (-.3, 0, -.6), (-.3, 0), .3, 2)), (5, pose((-.95, 0, .06), (.85, 0, -.7), (-1.3, .1), .5, 34, 0, -.5, knee=(.55, -.12))), (9, pose((-.92, 0, .06), (.95, 0, -.75), (-1.26, .1), .45, 32, 0, -.47, knee=(.58, -.12))),
                       (20, pose((-.92, 0, .06), (.95, 0, -.75), (-1.26, .1), -.55, 32, 0, -.47, knee=(.58, -.12))), (27, pose((-.35, 0, .1), (.3, 0, -.25), (-.55, .04), -.15, 13, 0, -.16, knee=(.25, -.05))), (34, STAND)),
    "land_stomp": once((0, pose(*arms(-.2, .4), (-.3, 0), .2, -4, 0, .1)), (6, pose((-2.3, 0, .35), (-2.3, 0, -.35), (-1.35, .05), .1, -10, 0, .22, knee=(.05, -.03))), (10, pose((.35, 0, .6), (.35, 0, -.6), (-.5, .16), .45, 16, 0, -.13, knee=(.35, -.16))),
                       (17, pose((.3, 0, .5), (.3, 0, -.5), (-.45, .14), .1, 12, 0, -.1, knee=(.3, -.14))), (26, STAND)),
    "land_slide": once((0, pose(*arms(-.1, .3), (-.3, 0), .3, -8)), (5, pose((.75, 0, .5), (-.75, 0, -.5), (-.95, .05), .25, -20, 6, -.26, knee=(.62, -.1))), (17, pose((.7, 0, .55), (-.6, 0, -.6), (-.9, .05), .2, -17, 4, -.23, knee=(.6, -.1))), (28, STAND)),
    # tucked for the turn (Flight.java turns the body), opened to land
    "land_flip": once((0, pose(*arms(-.4, .3), (-.3, 0), .2, 0, 0, .1)), (5, pose(*arms(-1.7, .1), (-1.35, 0), .5, 0, 0, .75)), (12, pose(*arms(-1.2, .2), (-1.2, 0), .4, 0, 0, .7)), (18, pose(*arms(.3, .5), (-.5, 0), .4, 14, 0, -.16)), (22, pose(*arms(.2, .35), (-.4, 0), .2, 11, 0, -.12)), (30, STAND)),
})
del MOVES["touchdown"], MOVES["touchdown_hard"]

# Other ways of flying (gear/FlightStyle.java). A style holds only the moves it does differently; the rest are the ones above.
UP = -2.97                                                 # an arm stretched out past the head
def restyle(style, make, *names):
    for n in names:
        again, keys = MOVES[n]
        MOVES[style + "_" + n] = again, [(t, make(n, p)) for t, p in keys]

PULL = ("cruise", "needle", "bank_right", "bank_left")
lead = lambda n, p: hands(p, (UP if n in PULL else -2.35, 0, .06), p["left_arm"])
restyle("ace", lead, "glide", "turn_right", "turn_left", *PULL)
restyle("ace", lambda n, p: hands(p, (-.3, 0, .12), (.12, 0, -.2)), "hover")
restyle("arrow", lambda n, p: hands(p, (UP if n in PULL else -2.5, 0, -.1), (UP if n in PULL else -2.5, 0, .1)), "glide", *PULL)
restyle("arrow", lambda n, p: hands(p, (-.12, 0, .1), (-.12, 0, -.1)), "hover")
wing = lambda n, p: hands(p, (.42, 0, {"hover": .4, "needle": .3}.get(n, .72)), (.42, 0, -{"hover": .4, "needle": .3}.get(n, .72)))
restyle("delta", wing, "hover", "glide", "side_right", "side_left", "turn_right", "turn_left", "rise", *PULL)
rest = lambda p: hands(p, (-2.72, 0, -.42), (-2.72, 0, .42))
MOVES["drifter_hover"] = loop(110, lambda a: rest(pose(legs=(-.32 + s(a - 1.5) * .05, 0), head=.18, tilt=-24 + s(a) * 2, lean=c(a) * 4, sink=s(a + .6) * .06)))
MOVES["drifter_glide"] = loop(100, lambda a: rest(pose(legs=(.05 + s(a - 1.5) * .05, 0), head=-.35, tilt=30 + s(a) * 2, lean=8 + c(a) * 4, sink=s(a + .6) * .04)))
MOVES["drifter_cruise"] = loop(120, lambda a: rest(pose(legs=(.03 + s(a - 1.5) * .04, 0), head=-1.0, tilt=84 + s(a) * 1.5, lean=26 * s(a))))
restyle("drifter", lambda n, p: rest(p), "rise", "turn_right", "turn_left", "bank_right", "bank_left")
def heavy(n, p):
    tilt, lean = {"glide": 24, "cruise": 62, "bank_right": 66, "bank_left": 66}.get(n, p["body"][0]), p["body"][2] * .7
    return {**hands(p, (.2, 0, .36), (.2, 0, -.36)), "head": (p["head"][0] * tilt / max(tilt, p["body"][0], 1), 0, 0), "body": (tilt, 0, lean)}
restyle("titan", heavy, "hover", "glide", "side_right", "side_left", "rise", "turn_right", "turn_left", "cruise", "bank_right", "bank_left")


def animations():
    out = {}
    for name, (again, keys) in MOVES.items():
        bones = {b: {"rotation": {}} for b in SIGNS}
        bones["body"]["position"] = {}
        for t, p in keys:
            at = f"{t / 20:.4f}"
            for b, sign in SIGNS.items():
                deg = p[b] if b == "body" else [math.degrees(v) for v in p[b]]
                bones[b]["rotation"][at] = {"vector": [round(v * k, 3) + 0.0 for v, k in zip(deg, sign)], "easing": "linear"}
            bones["body"]["position"][at] = {"vector": [0, round(p["sink"] * 16, 3) + 0.0, 0], "easing": "linear"}
        out["flight_" + name] = {"loop": again, "animation_length": keys[-1][0] / 20, "bones": bones}
    return {"format_version": "1.8.0", "animations": out}


def pack():
    """Path inside the jar -> bytes."""
    return {HOME + "pack.mcmeta": json.dumps({"pack": {"pack_format": 34, "description": "Skyforge flight moves, played by Player Animator"}}).encode(),
            HOME + "assets/skyforge/player_animations/flight.json": json.dumps(animations(), indent=1).encode()}


if __name__ == "__main__":
    import os, sys
    for path, data in pack().items():
        to = os.path.join(sys.argv[1], path[len(HOME):]); os.makedirs(os.path.dirname(to), exist_ok=True); open(to, "wb").write(data)
