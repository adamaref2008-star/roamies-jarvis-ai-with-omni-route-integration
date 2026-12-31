"""The flight moves, as a resource pack that ships inside the mod.

Every move is one Bedrock-style animation that Player Animator plays (and Blockbench opens). Run `python3 flight_pack.py out/`
to write the pack on its own; merge.py puts the same files in the jar. Both legs always get the same keys: they stay side by side.
Angles below are in radians for limbs (pitch, yaw, roll) and degrees for the body (tilt forward, lean right); sink is in blocks.
"""
import json, math

HOME = "resourcepacks/flight_animations/"
SIGNS = {"right_arm": (1, 1, 1), "left_arm": (1, 1, 1), "right_leg": (1, 1, 1), "left_leg": (1, 1, 1), "head": (1, 1, 1), "body": (1, 1, 1)}


def pose(ra=(0, 0, 0), la=(0, 0, 0), legs=(0, 0), head=0.0, tilt=0.0, lean=0.0, sink=0.0, knee=None):
    left = legs if knee is None else knee                  # only a landing puts one foot ahead of the other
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
MOVES = {
    "hover": loop(80, lambda a: pose((.1 + s(a) * .05, 0, .2 + c(a) * .04), (.1 - s(a) * .05, 0, -.2 - c(a) * .04), (-.05 + s(a) * .07, c(a) * .02), .05, 3 + s(a) * 3, c(a) * 4, s(a) * .09)),
    # hands beside the torso, riding the air: a slow roll from side to side that the feet follow a moment later
    "forward": loop(60, lambda a: pose((.1 + s(a) * .035, 0, .09 + c(a) * .02), (.1 - s(a) * .035, 0, -.09 + c(a) * .02), (.1 + s(2 * a) * .045, s(a - .8) * .035), -.85, 58 + s(2 * a) * 2, c(a) * 4.5, s(2 * a) * .03)),
    # sitting back into it: palms out in front pushing, feet swung forward, treading the air
    "backward": loop(36, lambda a: pose((-1.05 + s(a) * .09, .12, .2 + c(a) * .04), (-1.05 - s(a) * .09, -.12, -.2 + c(a) * .04), (-.62 + c(a) * .06, s(a) * .03), .32, -27 + s(a) * 2, c(a) * 4, s(2 * a) * .03)),
    # the moment it turns round to go back: tuck, throw the palms and feet out, settle
    "reverse": once((0, pose((.1, 0, .12), (.1, 0, -.12), (-.1, 0), .1, 10)), (3, pose((-.5, .3, -.05), (-.5, -.3, .05), (-1.0, 0), .5, 14, 0, -.05)), (7, pose((-1.45, .1, .34), (-1.45, -.1, -.34), (-.95, 0), .5, -44, 0, .05)),
                    (11, pose((-1.15, .12, .16), (-1.15, -.12, -.16), (-.55, 0), .3, -23)), (15, pose((-1.05, .12, .2), (-1.05, -.12, -.2), (-.62, 0), .32, -27))),
    # setting off: dip, throw the chest forward, hands snap in to the sides
    "lunge": once((0, pose((.1, 0, .2), (.1, 0, -.2), (-.05, 0), .05, 3)), (3, pose((-.35, .1, .3), (-.35, -.1, -.3), (-.45, 0), .2, -9, 0, -.06)), (7, pose((.4, 0, .2), (.4, 0, -.2), (.32, 0), -.95, 70)),
                  (11, pose((.05, 0, .07), (.05, 0, -.07), (.03, 0), -.8, 54)), (14, pose((.1, 0, .09), (.1, 0, -.09), (.1, 0), -.85, 58))),
    "up": loop(30, lambda a: pose((.02, 0, .08 + s(a) * .015), (.02, 0, -.08 - s(a) * .015), (.03 + s(a) * .02, 0), -.6, 4, s(a) * 2.5, .04)),
    "down": loop(30, lambda a: pose((-.2 + s(a) * .05, 0, .42 + c(a) * .05), (-.2 - s(a) * .05, 0, -.42 + c(a) * .05), (-.5 + c(a) * .04, 0), .45, -8, s(a) * 3)),
    # sliding sideways: lean in, near palm low, far palm pushing the air away
    "strafe_right": loop(40, lambda a: pose((.12, 0, .12 + s(a) * .03), (.05, 0, -.3 + s(a) * .04), (s(a) * .03, -.18), .05, 6, 33 + c(a) * 3)),
    # turning on the spot or at a cruise: roll into it, both hands by the torso, the outside one a little ahead, feet trailing wide
    "turn_right": loop(32, lambda a: pose((.3 + s(a) * .03, .1, .1), (-.22 + c(a) * .04, .1, -.18 + s(a) * .03), (.2 + s(a) * .03, .2), .08, 8, 36 + c(a) * 2.5)),
    # flat out: a dart, arms close, feet together
    "boost": loop(24, lambda a: pose((.07 + s(a) * .015, 0, .07), (.07 - s(a) * .015, 0, -.07), (.05 + s(2 * a) * .02, s(a - .8) * .015), -1.15, 90 + s(2 * a), c(a) * 2.5, 0)),
    # carving at speed: rolled right over, hands flat along the body, legs bent round the curve
    "bank_right": loop(24, lambda a: pose((.2 + s(a) * .03, .05, .13 + c(a) * .02), (-.1, 0, -.07), (-.16 + s(2 * a) * .025, .16), -1.0, 97, 68 + c(a) * 3)),
    "brake": loop(12, lambda a: pose((-1.35 + s(a) * .05, .15, .5), (-1.2 - s(a) * .05, -.15, -.5), (-.85, 0), .5, -40, 0, 0)),
    "fall": loop(24, lambda a: pose((-.5 + s(a) * .12, 0, 1.15), (-.5 - s(a) * .12, 0, -1.15), (-.3 + c(a) * .05, 0), .35, 8, s(a) * 5)),
    # crouch, palms down, and up the middle with a little corkscrew
    "takeoff": once((0, pose(legs=(0, 0))), (2, pose((.85, 0, .35), (.85, 0, -.35), (-.5, 0), .3, 20, 0, -.34)), (5, pose((.9, 0, .4), (.9, 0, -.4), (-.42, 0), .1, 14, 0, -.22)),
                    (8, pose((.05, 0, .14), (.05, 0, -.14), (.03, 0), -.8, -5, 12, .1)), (12, pose((.05, 0, .18), (.05, 0, -.18), (.03, 0), -.6, -2, -7, .05)), (16, pose((.1, 0, .4), (.1, 0, -.4), (0, 0), -.1, 2))),
    # gather in, then throw everything back at once
    "ignite": once((0, pose(**both(-.4, .2, -.2), legs=(-.4, 0), head=0, tilt=50)), (3, pose(**both(-1.05, .1, -.55), legs=(-1.0, 0), head=.4, tilt=36)), (5, pose(**both(-1.1, .1, -.55), legs=(-1.05, 0), head=.35, tilt=40)),
                   (7, pose(**both(.85, .75), legs=(.24, 0), head=-1.3, tilt=97)), (12, pose(**both(.3, .2), legs=(.05, 0), head=-1.15, tilt=90))),
    # chest up, both feet swung out in front, palms pushing the air away, then rocking back to rest
    "stop": once((0, pose(**both(.2, .2), legs=(.05, 0), head=-.9, tilt=70)), (4, pose(**both(-1.2, .42, .1), legs=(-.82, 0), head=.5, tilt=-38, sink=-.04)), (12, pose(**both(-1.1, .46, .1), legs=(-.7, 0), head=.45, tilt=-30)),
                 (17, pose(**both(-.2, .7), legs=(.12, 0), head=0, tilt=9)), (22, pose(**both(.12, .62), legs=(-.05, 0), head=.05, tilt=3))),
    # down on one knee with a hand to the ground, a beat, and up
    "land": once((0, pose((-.4, 0, .9), (-.4, 0, -.9), (-.3, 0), .3, 6)), (3, pose((-.75, 0, .1), (.95, 0, -.75), (-1.35, .12), .5, 27, 0, -.44, knee=(.95, -.1))), (12, pose((-.75, 0, .1), (.95, 0, -.75), (-1.35, .12), .5, 27, 0, -.44, knee=(.95, -.1))),
                 (16, pose((-.3, 0, .1), (.35, 0, -.3), (-.5, .05), .1, 10, 0, -.16, knee=(.35, -.04))), (20, pose())),
    # left alone for a while
    "idle_hand": loop(60, lambda a: pose((-1.35 + s(a) * .04, -.65, .05), (.2, 0, -.5), (-.05, 0), .42, 4, 3 + c(a) * 2, s(a) * .06)),
    "idle_recline": loop(60, lambda a: pose((-.25, 0, .85 + s(a) * .05), (-.25, 0, -.85 - s(a) * .05), (-.42, 0), .1, -20, s(a) * 6, c(a) * .06)),
    "idle_tip": loop(60, lambda a: pose((-.1, 0, 1.25 + s(a) * .05), (.3, 0, -.3), (.08, .05), 0, 5, -17 + c(a) * 2, s(a) * .06)),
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
