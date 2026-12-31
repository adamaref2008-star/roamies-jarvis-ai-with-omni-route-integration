"""The flight moves, as a resource pack that ships inside the mod.

Every move is one Bedrock-style animation that Player Animator plays (and Blockbench opens). Run `python3 flight_pack.py out/`
to write the pack on its own; merge.py puts the same files in the jar. Both legs get the same keys and lean in on each other until the boots touch, and the hands
ride on the hips: only going backwards, stopping, taking off and landing let go of that.
Angles below are in radians for limbs (pitch, yaw, roll) and degrees for the body (tilt forward, lean right); sink is in blocks.
"""
import json, math

HOME = "resourcepacks/flight_animations/"
SIGNS = {"right_arm": (1, 1, 1), "left_arm": (1, 1, 1), "right_leg": (1, 1, 1), "left_leg": (1, 1, 1), "head": (1, 1, 1), "body": (1, 1, 1)}


NEAR = .02, .075                                           # one foot a hair ahead, so the boots never fight over the same spot; both leaning in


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


def loop(ticks, make, steps=8):
    """Keys sampled round a cycle; make gets the angle."""
    return True, [(round(ticks * i / steps), make(math.tau * (i % steps) / steps)) for i in range(steps + 1)]


def once(*keys):
    return False, list(keys)


s, c = math.sin, math.cos
def side(x=.05, out=.03, sway=0.0):
    """Both hands on the hips. Sway swings them opposite ways, just enough to look alive."""
    return {"ra": (x + sway, 0, out), "la": (x - sway, 0, -out)}


def arms(**k):
    k = side(**k)
    return k["ra"], k["la"]


MOVES = {
    # standing on the jets: the body hangs from the shoulders and the feet drift under it
    "hover": loop(80, lambda a: pose(*arms(x=.05, sway=s(a) * .03), (-.03 + s(a) * .06, c(a) * .025), .05, 3 + s(a) * 2.5, c(a) * 3, s(a) * .08)),
    "forward": loop(60, lambda a: pose(*arms(x=.07, sway=s(a) * .02), (.08 + s(2 * a) * .04, s(a - .8) * .03), -.85, 58 + s(2 * a) * 2, c(a) * 4, s(2 * a) * .03)),
    # sitting back into it: palms out in front pushing, feet swung forward
    "backward": loop(36, lambda a: pose((-1.0 + s(a) * .07, .12, .1 + c(a) * .03), (-1.0 - s(a) * .07, -.12, -.1 + c(a) * .03), (-.6 + c(a) * .05, s(a) * .03), .32, -27 + s(a) * 2, c(a) * 4, s(2 * a) * .03)),
    "reverse": once((0, pose(*arms(), (-.05, 0), .1, 10)), (3, pose((-.5, .3, -.02), (-.5, -.3, .02), (-.95, 0), .5, 14, 0, -.05)), (7, pose((-1.4, .1, .2), (-1.4, -.1, -.2), (-.9, 0), .5, -42, 0, .05)),
                    (11, pose((-1.1, .12, .1), (-1.1, -.12, -.1), (-.54, 0), .3, -23)), (15, pose((-1.0, .12, .1), (-1.0, -.12, -.1), (-.6, 0), .32, -27))),
    # setting off: dip, throw the chest forward, hands snap in
    "lunge": once((0, pose(*arms(), (-.03, 0), .05, 3)), (3, pose((-.3, .1, .12), (-.3, -.1, -.12), (-.4, 0), .2, -9, 0, -.06)), (7, pose(*arms(x=.3, out=.05), (.26, 0), -.95, 69)),
                  (11, pose(*arms(x=.03), (.03, 0), -.8, 55)), (14, pose(*arms(x=.07), (.08, 0), -.85, 58))),
    "up": loop(30, lambda a: pose(*arms(x=.02, sway=s(a) * .01), (.03 + s(a) * .02, 0), -.6, 4, s(a) * 2.5, .04)),
    "down": loop(30, lambda a: pose(*arms(x=-.08, out=.06, sway=s(a) * .03), (-.3 + c(a) * .04, 0), .45, -8, s(a) * 3)),
    "strafe_right": loop(40, lambda a: pose(*arms(x=.06, sway=s(a) * .03), (s(a) * .03, -.14), .05, 6, 33 + c(a) * 3)),
    # turning: roll into it, the outside hand a touch ahead along the hip, feet trailing wide together
    "turn_right": loop(32, lambda a: pose((.16 + s(a) * .02, 0, .03), (-.1 + c(a) * .02, 0, -.03), (.16 + s(a) * .03, .17), .08, 8, 36 + c(a) * 2.5)),
    # flat out: one straight line from helmet to boots
    "boost": loop(24, lambda a: pose(*arms(x=.04, out=.02, sway=s(a) * .008), (.04 + s(2 * a) * .018, s(a - .8) * .012), -1.15, 90 + s(2 * a), c(a) * 2.5, 0)),
    # straight down: arms pinned, chin in, a slow twist
    "dive": loop(40, lambda a: pose(*arms(x=.1, out=-.03, sway=s(2 * a) * .006), (.02 + s(2 * a) * .01, 0), -1.35, 90, s(a) * 14, 0)),
    "bank_right": loop(24, lambda a: pose((.12 + s(a) * .02, 0, .02), (-.05, 0, -.02), (-.13 + s(2 * a) * .025, .13), -1.0, 97, 68 + c(a) * 3)),
    "brake": loop(12, lambda a: pose((-1.3 + s(a) * .05, .15, .24), (-1.2 - s(a) * .05, -.15, -.24), (-.8, 0), .5, -40, 0, 0)),
    "fall": loop(24, lambda a: pose((-.35 + s(a) * .1, 0, .62), (-.35 - s(a) * .1, 0, -.62), (-.3 + c(a) * .05, 0), .35, 8, s(a) * 5)),
    # crouch, palms down, and up the middle with a little corkscrew
    "takeoff": once((0, pose(legs=(0, 0), close=False)), (2, pose((.7, 0, .2), (.7, 0, -.2), (-.5, 0), .3, 20, 0, -.34)), (5, pose((.75, 0, .22), (.75, 0, -.22), (-.42, 0), .1, 14, 0, -.22)),
                    (8, pose(*arms(x=.04), (.03, 0), -.8, -5, 12, .1)), (12, pose(*arms(x=.04), (.03, 0), -.6, -2, -7, .05)), (16, pose(*arms(), (0, 0), -.1, 2))),
    # gather in, then throw everything back at once
    "ignite": once((0, pose((-.3, -.2, .1), (-.3, .2, -.1), (-.35, 0), 0, 50)), (3, pose((-.9, -.5, .05), (-.9, .5, -.05), (-.9, 0), .4, 38)), (5, pose((-.95, -.5, .05), (-.95, .5, -.05), (-.95, 0), .35, 41)),
                   (7, pose(*arms(x=.42, out=.1), (.2, 0), -1.3, 96)), (12, pose(*arms(x=.05, out=.02), (.04, 0), -1.15, 90))),
    # chest up, both feet swung out in front, palms pushing the air away, then rocking back to rest
    "stop": once((0, pose(*arms(), (.05, 0), -.9, 70)), (4, pose((-1.2, .1, .24), (-1.2, -.1, -.24), (-.8, 0), .5, -38, 0, -.04)), (11, pose((-1.1, .1, .22), (-1.1, -.1, -.22), (-.68, 0), .45, -30)),
                 (16, pose(*arms(x=-.1, out=.08), (.1, 0), 0, 9)), (22, pose(*arms(), (-.03, 0), .05, 3))),
    # came down hard: one knee, a hand to the ground, a beat, and up
    "land": once((0, pose((-.4, 0, .5), (-.4, 0, -.5), (-.3, 0), .3, 6)), (3, pose((-.75, 0, .1), (.95, 0, -.6), (-1.35, .12), .5, 27, 0, -.44, knee=(.95, -.1))), (13, pose((-.75, 0, .1), (.95, 0, -.6), (-1.35, .12), .5, 27, 0, -.44, knee=(.95, -.1))),
                 (18, pose((-.3, 0, .1), (.35, 0, -.25), (-.5, .05), .1, 10, 0, -.16, knee=(.35, -.04))), (22, pose(close=False))),
    # set down gently: the knees give, the hands steady, and it stands
    "land_soft": once((0, pose(*arms(x=-.1, out=.1), (-.25, 0), .3, -4)), (4, pose((.3, 0, .2), (.3, 0, -.2), (-.42, 0), .28, 13, 0, -.17)), (9, pose((.12, 0, .1), (.12, 0, -.1), (-.12, 0), .1, 4, 0, -.05)), (14, pose(close=False))),
    # left alone for a while: looks about, leans back, tips over a little
    "idle_hand": loop(60, lambda a: pose(*arms(sway=s(a) * .03), (-.05, s(a) * .03), .35, 6 + c(a) * 2, c(a) * 3, s(a) * .06)),
    "idle_recline": loop(60, lambda a: pose(*arms(x=-.12, out=.05, sway=s(a) * .02), (-.34, 0), .1, -19, s(a) * 5, c(a) * .06)),
    "idle_tip": loop(60, lambda a: pose(*arms(sway=c(a) * .03), (.07, .05), 0, 5, -16 + c(a) * 2, s(a) * .06)),
}
for name in ("strafe", "turn", "bank"):
    again, keys = MOVES[name + "_right"]
    MOVES[name + "_left"] = again, [(t, flip(p)) for t, p in keys]


def animations():
    out = {}
    for name, (again, keys) in MOVES.items():
        bones = {b: {"rotation": {}} for b in SIGNS}
        bones["body"]["position"] = {}
        for t, p in keys:
            at = f"{t / 20:.4f}"
            for b, sign in SIGNS.items():
                deg = p[b] if b == "body" else [math.degrees(v) for v in p[b]]
                bones[b]["rotation"][at] = {"vector": [round(v * k, 3) + 0.0 for v, k in zip(deg, sign)], "easing": "easeInOutSine" if not again else "linear"}
            bones["body"]["position"][at] = {"vector": [0, round(p["sink"] * 16, 3) + 0.0, 0], "easing": "easeInOutSine" if not again else "linear"}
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
