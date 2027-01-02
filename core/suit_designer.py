"""core/suit_designer.py — turns "make me a fast ice suit" into a design the Skyforge mod can build.

The mod checks and limits everything again, so nothing here can break a game: a word it does not
know is dropped, and a number that is too big is brought down.
"""
from __future__ import annotations

import json

BODIES = {
    "vanguard": "balanced and heroic", "kestrel": "slim early flyer", "anvil": "bulky and industrial", "courier": "light and compact",
    "swarm": "shoulder missile racks", "colossus": "huge and heavy", "warden": "soldier with a back cannon", "manta": "smooth, finned, for water",
    "wraith": "angular stealth", "lifeline": "clean medical", "courser": "runner with sprung legs", "cinder": "vented, for heat",
    "quarry": "blocky miner", "nova": "sleek nano", "tempest": "sleek nano, swept back", "umbra": "sleek nano, sharp"}
TRIGGERS = {
    "key": "when the pilot presses its key or tells you to use it", "hit": "when they hit something", "hurt": "when they are hurt",
    "kill": "when they defeat something", "landing": "when they land from flight or a fall", "jump": "when they jump",
    "low_health": "when hurt below a third of health", "always": "all the time", "flying": "while flying", "boosting": "while boosting",
    "sneaking": "while sneaking", "in_water": "in water", "at_night": "at night", "on_fire": "while burning"}
EFFECTS = {
    "shockwave": "damage and knock back", "lightning": "strike with lightning", "explosion": "blast, never breaks blocks", "freeze": "freeze solid",
    "burn": "set alight", "drain": "steal health", "poison": "", "wither": "", "weaken": "", "blind": "", "slow": "", "reveal": "outline through walls",
    "lift": "float them up", "pull": "drag towards", "push": "throw away", "missiles": "seeking missiles", "heal": "", "shield": "extra hearts",
    "regeneration": "", "speed": "", "haste": "mine faster", "strength": "", "resistance": "take less damage", "high_jump": "", "invisible": "",
    "night_vision": "", "water_breathing": "", "fireproof": "", "slow_fall": "", "blink": "teleport where they look", "dash": "burst forward",
    "repair": "mend the armour", "recharge": "suit energy back (not on key)", "cool": "lower suit heat", "magnet": "pull in dropped items",
    "deflect": "turn arrows away", "guardian": "beam nearby monsters by itself", "mine": "dig out a block of stone (key only)", "grow": "grow crops"}

_POWER = """A power is {"name": "2-3 words", "trigger": one of TRIGGERS, "where": "self" | "around" | "aim" (where they look),
"effects": [1 to 3 of EFFECTS], "strength": 1-10, "radius": 1-16 blocks, "seconds": 1-30, "cooldown": seconds, "energy": 5-400}.
Suits hold about 3000 energy. Things that run all the time should cost 1-10 energy and stay weak."""
_COLOURS = 'Colours are "#RRGGBB". Pick a palette that fits the idea and has clear contrast; glow is the light of the eyes, core and jets.'
_SHAPES = {
    "suit": f"""{{"name": "1-2 words", "story": "one short sentence", "body": one of BODIES, "primary", "secondary", "accent", "dark", "glow": colours,
"pattern": "plain" | "stripes" | "panels" | "camo" | "circuit" | "scales" | "fade" | "steel",
"power", "recharge", "speed", "agility", "armour", "damage": 1-10 each (5 is an ordinary suit; give it weak points as well as strong ones),
"punch", "run", "jump": 0-10 extra, "size": 0.6-1.6 (1 is normal), "weapons": 1-4 of ["pulse", "beam", "flame", "rotary"] (the first is the primary fire, the second the secondary fire), optional "primary_fire_colour" and "secondary_fire_colour": hex, only when they ask for a colour of fire or the picture shows one, optional "flame": hex, the colour its jets burn in when flying, under the same rule,
"missiles": 0-16, "homing": bool, "lance": bool (big chest beam), "ice_proof": bool (flies high without icing), "space": 0-4,
"arrival": "sequence" | "remote" | "case" (how it flies onto them)}}
{_COLOURS}
A suit has no powers of its own: leave them out. Powers only come from modules and mechanics fitted into its three slots.""",
    "core": f"""{{"name": "1-3 words", "story": "one short sentence", "tier": 1-4 (3 runs every suit), "colour": colour,
"shape": "circle" | "triangle" | "hexagon" | "diamond" | "star" | "square" | "classic" (the frame on the chest; classic is a bare crystal),
"design": "stone" | "rings" | "spokes" | "coils" | "vortex" | "web" (the pattern of light inside it),
"capacity": 0.5-4 (times the suit's energy), "recharge": 0.5-5, "cooling": 0-5}}
Only if they ask for a nano suit in it (or a suit to go with it), add "suit": the nano suit that lives inside this core and pours out of it.
Make it match: the same idea, and colours built round the core's own. "suit" is {{"name": "1-2 words, not the core's name", "story": "one short sentence",
"body": "nova" (guards on the shoulders) | "tempest" (fins, fast) | "umbra" (hood and tails, stealth), "primary", "secondary", "accent", "dark", "glow": colours (glow is the core's colour),
"pattern": "plain" | "stripes" | "panels" | "camo" | "circuit" | "scales" | "fade" | "steel", "power", "recharge", "speed", "agility", "armour", "damage": 1-10 each (5 is ordinary),
"punch", "run", "jump": 0-10 extra, "weapons": 1-4 of ["pulse", "beam", "flame", "rotary"], "missiles": 0-16, "homing": bool, "lance": bool}}.
The core then has to be tier 3 or 4. To change the suit of a core that has one, give "suit" with only the fields that change.
A core should lean one way: a huge slow one, a small one that refills fast, and so on. It has no powers: leave them out.
{_COLOURS}""",
    "mechanic": _POWER + "\nReply with one power."}

_SCRATCH = """
This suit is made FROM SCRATCH: "body" is "scratch", and you model its shape yourself with these extra fields:
"frame": "lean" | "slim" | "standard" | "heavy" (how thick the shell under everything is; lean is a narrow, athletic body),
"shell": {"head","body","waist","arms","legs","boots": a paint each} (the plain under-layer),
"parts": [16 to 44 plates], each {"on": place, "box": [x, y, z, width, height, depth], "paint": paint, "turn": [rx, ry, rz] degrees (leave out if 0), "mirror": true},
"colour1", "colour2", "colour3": three more colours of your own, for whatever the five main ones can't show,
"face": 14 strings of 16 letters (the mask from the front: eyes in g), "chest": 24 strings of 16 letters, "back": 24 strings of 16 letters.
A paint is primary, secondary, accent, dark, glow, 1, 2 or 3; in the letter paintings p, s, a, d, g, 1, 2, 3, and "." keeps the shell.
Units are pixels, 16 to a block. y points DOWN, the front is NEGATIVE z, x runs left to right as you look at it FROM THE FRONT, 0 is the middle.
box x,y,z is the plate's smallest corner; "turn" spins it about its own centre. Shells already there:
- on "head": x -4..4, y -8 (top) to 0 (neck), z -4..4. The mask is at z -5; crests, horns and fins go above y -8.
- on "body": x -4..4, y 0 (shoulders) to 12 (hips), z -2..2 (heavy: about 1 more all round). The chest is near z -3, the back near z 3.
- on "arms": x -2 (outer side) to 2 (body side), y 0 (shoulder top) to 12 (hand), z -2..2, given for the wearer's right arm and copied to the left.
- on "legs": x -2 (outer side) to 2, y 0 (hip) to 12 (sole), z -2..2, copied the same way.
- "right_arm", "left_arm", "right_leg", "left_leg" are for something on one side only.
"mirror": true on a head or body plate copies it to the other side (give it at positive x, never in the middle).
A plate must stick out 0.5 to 2 past its shell to be seen, and overlap it so nothing floats. Blocks stay straight; only thin fins and slopes turn, by 10 to 35. Big fins and wings may reach 12 out.
Work from large to small: helmet shape, chest plates, shoulders, backpack or wings, forearms, belt and skirts, thighs, knees, shins,
boots, then trims and lights. Layer plates of different paints so edges read clearly, and use turned plates for slopes and swept shapes.
Example plates: {"on":"body","box":[0.4,1,-4,4,3.8,1.4],"paint":"secondary","turn":[0,14,0],"mirror":true} a sloped chest plate pair;
{"on":"arms","box":[-2.9,-1.4,-3,5.2,3.6,6],"paint":"accent","turn":[0,0,-12]} shoulders; {"on":"legs","box":[-2.6,4.4,-3.4,3.8,2.6,1.6],"paint":"accent","turn":[-10,0,0]} knees."""
_PICTURE = """
A picture is attached: it shows the look they want. Study it before you model: the outline first (bulk, shoulder width, helmet shape,
horns, wings, cape, tail), then where every colour sits, then trims and lights. Take the colours from the picture and rebuild
what you see, plate by plate, so the suit is recognisable from the front, the side and the back; make a sensible guess at the sides you
cannot see. It can be a drawing, a photo, a toy or any object: turn whatever it is into wearable armour. Then apply the changes they
asked for on top; where they disagree with the picture, they win. Compare sizes with the head: if a shoulder in the picture is as wide
as the head, make it 8 wide; if the helmet has three fins, give it three. Put the big painted areas in "shell" and the small ones in plates
or the letter paintings. Colours that change half way down an arm or leg are plates wrapped round that part.
If the picture shows a character or suit from a film, comic, game or brand, do not copy it: keep its feel (heavy, sleek, winged) and
make a new suit with its own name, outline, colour scheme and face, and add "note": "one short sentence saying you made an original one"."""

_SERIOUS = """
Make it look SERIOUS: real military hardware, never a toy or a cartoon.
- "frame": "lean". Athletic and narrow at the waist; nothing balloons. Plates stand 0.4 to 1 out and lie close together, in two or three thin layers.
- Three or four deep, desaturated main colours with metal between them; "pattern": "steel". One small light colour, used only for the eyes, the core and thin seams.
- The mask: narrow angled eyes one row high, a brow over them, cheeks and a jaw in different paints. Never round eyes, a smile, teeth or big flat areas.
- Build it in layers: brow, cheek guards, jaw and a low crest on the head; collar, split chest plates round the core, ribs, belt and a back unit; two-step shoulders;
  forearm guards; thigh, knee and shin plates, with a dark joint showing between each.
- No oversized shoulders, spikes, capes, logos or stickers unless they asked for them."""
_PLAYFUL = ("cute", "cartoon", "funny", "silly", "chibi", "toy", "goofy", "kawaii", "playful", "anime")


def serious(request: str) -> bool:
    """Every suit is a serious one unless they ask for something else."""
    return not any(w in request.lower() for w in _PLAYFUL)


def _sample() -> str:
    """The plates of one of Skyforge's own suits: what good work looks like, in the same numbers."""
    from pathlib import Path
    try:
        every = json.loads((Path(__file__).resolve().parent.parent / "minecraft/skyforge-ai/src/main/resources/skyforge_suits/builtin.json").read_text("utf-8"))
        return ("\nThe plates of a finished suit, to show how fine the work should be. Do NOT reuse them; yours has another shape:\n"
                + json.dumps(next(s for s in every if s.get("name") == "Vesper")["parts"], separators=(",", ":"))[:6000])
    except (OSError, ValueError, KeyError, StopIteration):
        return ""


def _words(table: dict) -> str:
    return ", ".join(f"{k} ({v})" if v else k for k, v in table.items())


def prompt(kind: str, request: str, old: dict | None = None, taken: str = "", scratch: bool = False, seen: bool = False, read: bool = False) -> str:
    task = (f"Change this {kind}: {json.dumps(old)}\nReply with a JSON object holding only the fields that change." if old else
            f"Design one {kind}. Reply with one JSON object of this shape.")
    return (f"You design powered armour for a Minecraft mod.\n{task}\n\n{_SHAPES[kind]}\n\n"
            f"{_PLATES if read else (_SCRATCH if scratch else '') + (_PICTURE if seen else '') + (_SERIOUS + _sample() if scratch and not seen and not old and serious(request) else '')}\n\nBODIES: {_words(BODIES)}\nTRIGGERS: {_words(TRIGGERS)}\nEFFECTS: {_words(EFFECTS)}\n"
            f"Already used names: {taken or 'none'}\n\n"
            "Follow what the player asked for exactly where they were specific, and be inventive where they weren't. "
            + ("Give it its own name, not one from a film, comic or game. " if read else
               "Make it an original design with its own name and colours, not one from a film, comic or game; if they name one, "
               "keep the feel of it (fast, heavy, stealthy) and invent the rest. ")
            + "If they gave a name of their own, use it.\n\n"
            f"The player asked: {request}\n\nJSON only.")


def colours(picture, most: int = 9) -> list[tuple[str, int]]:
    """The picture's own colours as (#RRGGBB, percent), without its background."""
    img = picture.convert("RGB").copy()
    img.thumbnail((160, 160))
    small = img.quantize(24)
    table, w, h = small.getpalette(), *small.size
    px = list(small.getdata())
    edge = px[:w] + px[-w:] + px[::w] + px[w - 1::w]

    def rgb(i):
        return tuple(table[i * 3:i * 3 + 3])

    def far(a, b):
        return sum((x - y) ** 2 for x, y in zip(a, b)) ** .5

    around = [rgb(i) for i in set(edge) if edge.count(i) > len(edge) * .12]
    # what is like the edges is background, unless it is most of the middle too
    middle = [px[y * w + x] for y in range(h // 5, h * 4 // 5) for x in range(w // 4, w * 3 // 4)]
    seen: list[list] = []
    for i in sorted(set(px), key=px.count, reverse=True):
        c = rgb(i)
        n = middle.count(i) if any(far(c, a) < 26 for a in around) else px.count(i)
        if n < len(px) * .004:
            continue
        near = next((k for k in seen if far(k[0], c) < 30), None)
        if near:
            near[1] += n
        else:
            seen.append([c, n])
    total = sum(k[1] for k in seen) or 1
    seen.sort(key=lambda k: -k[1])
    return [("#%02X%02X%02X" % c, max(1, round(100 * n / total))) for c, n in seen[:most]]


_PLATES = """
The suit in the attached picture has ALREADY been measured and painted onto the body from the picture itself: mask, chest, arms, legs, every colour and marking.
Your job is only the solid things that stand out from that body, plus its name, story and numbers.
"body" is "scratch". Give "parts": [6 to 36 plates], each {"on": place, "box": [x, y, z, width, height, depth], "paint": letter, "turn": [rx, ry, rz], "mirror": true}.
Do NOT give "face", "chest", "back", "shell", "pattern" or colours; they are done. Do not add anything the picture doesn't have.
Units are Minecraft pixels. y points DOWN, the front is NEGATIVE z, x runs left to right as you look at it from the front, 0 is the middle.
box x, y, z is the plate's smallest corner. The body it sits on, already there:
- "head": x -4..4, y -8 (top) to 0 (neck), z -4..4. Never cover the mask (the front between y -6.5 and -2).
- "body": x -4..4, y 0 (shoulders) to 12 (hips), z -2..2.
- "arms": x -2 (outer side) to 2 (body side), y 0 (shoulder top) to 12 (hand), z -2..2, copied to the other arm.
- "legs": x -2 (outer side) to 2, y 0 (hip) to 12 (sole), z -2..2, copied to the other leg.
- "right_arm", "left_arm", "right_leg", "left_leg" for something on one side only.
"mirror": true copies a head or body plate to the other side; give that plate at positive x.
How to keep it looking right:
- One plate for one thing you can see: a shoulder pad, a crest, a knee pad, a belt, a backpack, a fin. Not a pile of slabs.
- Every plate overlaps the body and stands 0.5 to 2 out of it. Only fins, horns, wings and cannons reach further.
- Leave "turn" out unless the thing clearly leans in the picture, then one angle of 10 to 35. Blocks stay straight.
- Sizes come from the picture: the head is 8 wide, so a shoulder half as wide as the head is 4 wide.
- Both sides the same when the picture is.
Example: {"on":"arms","box":[-2.75,-0.75,-2.75,5,3,5.5],"paint":"s"} shoulder pads; {"on":"legs","box":[-1.5,4.5,-3.25,3,2,1],"paint":"a"} knees;
{"on":"head","box":[-0.5,-10,-3,1,2.5,7],"paint":"a"} a crest; {"on":"body","box":[-3,1,2,6,8,2],"paint":"d"} a backpack.
If the player asked for a colour the picture doesn't have, give "recolour": {letter: "#RRGGBB"}, only then."""


_LOOK = """You built this suit from the first picture. The second picture is your suit so far, drawn from the front, the side and the back.
Compare them like a strict art teacher: outline first, then the size of each part beside the head, then where each colour sits, then the mask.
Find what is wrong or missing and correct it. The suit now, with a number for each plate:
%s

%s
The player also asked: %s

Reply with one JSON object holding only corrections:
{"remove": [plate numbers], "change": {"plate number": {only the fields that change}}, "add": [new plates], and any of
"primary","secondary","accent","dark","glow","colour1","colour2","colour3","frame","shell","face","chest","back","pattern" that should change}.
At most 48 plates in the end, fewer is better. Plates must touch the shell or another plate. If it already matches well, reply {}. JSON only."""


def _crop(picture, box, room: float = .12):
    """The part of a picture a model pointed at, enlarged; None if that makes no sense."""
    try:
        y0, x0, y1, x1 = (float(v) / 1000 for v in box)
    except (TypeError, ValueError):
        return None
    if not (0 <= x0 < x1 <= 1.001 and 0 <= y0 < y1 <= 1.001) or (x1 - x0) * (y1 - y0) < .002:
        return None
    dx, dy, (w, h) = (x1 - x0) * room, (y1 - y0) * room, picture.size
    out = picture.crop((int(max(0, x0 - dx) * w), int(max(0, y0 - dy) * h), int(min(1, x1 + dx) * w), int(min(1, y1 + dy) * h)))
    k = min(4, 768 / max(out.size))
    return out.resize((max(1, int(out.width * k)), max(1, int(out.height * k)))) if k > 1 else out


def corrected(spec: dict, fix: dict) -> dict:
    """A design with the designer's own corrections in it."""
    parts = [dict(p) for p in spec.get("parts") or [] if isinstance(p, dict)]
    for k, v in (fix.get("change") or {}).items() if isinstance(fix.get("change"), dict) else ():
        if str(k).isdigit() and int(k) < len(parts) and isinstance(v, dict):
            parts[int(k)].update(v)
    gone = {int(k) for k in fix.get("remove") or [] if str(k).isdigit()} if isinstance(fix.get("remove"), list) else set()
    parts = [p for i, p in enumerate(parts) if i not in gone]
    parts += [p for p in fix.get("add") or [] if isinstance(p, dict)] if isinstance(fix.get("add"), list) else []
    if len(parts) < (1 if spec.get("skin") else 6):
        return spec
    fields = ("primary", "secondary", "accent", "dark", "glow", "colour1", "colour2", "colour3", "frame", "face", "chest", "back", "pattern")
    if spec.get("skin"):                              # what was read from the picture stays
        fields = ()
    out = {**spec, **{k: fix[k] for k in fields if fix.get(k)}, "parts": parts[:96]}
    if isinstance(fix.get("shell"), dict) and not spec.get("skin"):
        out["shell"] = {**(spec.get("shell") if isinstance(spec.get("shell"), dict) else {}), **fix["shell"]}
    return out


def design(kind: str, request: str, old: dict | None = None, taken: str = "", picture=None, scratch: bool = False, tell=None) -> dict | None:
    """A design as the mod's own fields, or None if no model answered with one.
    `picture` is a PIL image of the look they want; `scratch` models a new body instead of picking one;
    `tell` hears how it is going."""
    from core import gemini
    say = tell or (lambda text: None)
    scratch = kind == "suit" and (scratch or picture is not None or (old or {}).get("body") == "scratch")
    look, seen, notes = [], None, {}
    if picture is not None:
        from core import suit_reader
        look = [picture]
        for _ in range(2):                            # a slip in pointing is usually gone the second time
            notes = gemini.as_json([suit_reader.STUDY, picture], tier=gemini.SMART, timeout_ms=60000)
            notes = notes if isinstance(notes, dict) else {}
            known = str(notes.get("known") or "").strip().lower() not in ("", "none", "no", "unknown", "empty", "null")
            if known:
                break
            try:
                seen = suit_reader.read(picture, notes)
            except Exception as e:                    # an odd picture; the slower way still works
                print(f"[Suit] couldn't measure the picture: {e}")
            if seen:
                break
        view = next((v for v in notes.get("views") or [] if isinstance(v, dict)), {}) if isinstance(notes.get("views"), list) else {}
        head = _crop(picture, view.get("head"))
        look = [picture] + ([head] if head and not seen else [])
    skin = (old or {}).get("skin") or {}
    if skin:                                          # shown the short way; what comes back is put into the skin below
        old = {k: v for k, v in old.items() if k != "skin"}
        old.update(face=skin.get("head_front", [])[2:], chest=skin.get("body_front"), back=skin.get("body_back"))
    ask = prompt(kind, request, old, taken, scratch, picture is not None, bool(seen))
    if skin and picture is None:
        ask += ("\n\nThis suit's paint was copied from a picture. To change a colour, change the colour itself (primary, secondary...), "
                "not the paintings. The arms and legs have paintings too, which you can't see here.")
    if seen:
        ask += (f"\n\nThe paints, by letter: {json.dumps(seen['palette'])}. What stands out from the body in the picture: "
                f"{json.dumps(notes.get('sticks_out') or [])[:3000]} {str(notes.get('note') or '')[:300]}")
        say("I've copied the paint straight from your picture. Now the parts that stick out…")
    elif picture is not None:
        ask += ("\n\nThe picture's own colours, biggest first: " + ", ".join(f"{c} {n}%" for c, n in colours(picture))
                + (f"\nWhat a careful look at it found: {json.dumps(notes)[:4000]}" if notes else "")
                + ("\nThe second picture is its head enlarged." if len(look) > 1 else ""))
        say("I can see how it is built. Modelling the plates now…")
    for tier in (gemini.SMART, gemini.FAST):
        got = gemini.as_json([ask, *look] if look else ask, tier=tier, timeout_ms=100000 if scratch else 25000)
        if isinstance(got, list) and got:
            got = got[0]
        if isinstance(got, dict) and isinstance(got.get(kind), dict):
            got = got[kind]
        if isinstance(got, dict) and (old or got.get("name")):
            if kind == "mechanic" and not old and not got.get("effects"):
                continue
            if scratch and not old and not seen:
                if not isinstance(got.get("parts"), list) or len(got["parts"]) < 6:
                    continue                          # a bare shell is not a suit
            if scratch and (not old or picture is not None):
                got["body"], got["square"], got["skin"] = "scratch", True, {}
            elif skin:
                got = _repainted(got, skin)
            if seen:
                got = _dressed(got, seen)
            if scratch and isinstance(got.get("parts"), list) and (not old or picture is not None or old.get("square")):
                from core import suit_reader
                probe = seen["probe"] if seen else None
                got = suit_reader.tidy({**got, "frame": got.get("frame") or (old or {}).get("frame")}, probe=probe)
                if not got["frame"]:
                    del got["frame"]
            if look and isinstance(got.get("parts"), list):
                say("Comparing it with your picture…")
                got = _checked(got, look[0], request, seen["probe"] if seen else None)
            return got
    return None


def _repainted(got: dict, skin: dict) -> dict:
    """New paintings in a change belong in the skin, which is what a suit made from a picture shows."""
    new = dict(skin)
    for field, side, rows in (("face", "head_front", 14), ("chest", "body_front", 24), ("back", "body_back", 24)):
        grid = got.get(field)
        if isinstance(grid, list) and len(grid) == rows and all(isinstance(g, str) and len(g) == 16 for g in grid) and side in skin:
            new[side] = skin[side][:len(skin[side]) - rows] + grid
    return {**got, "skin": new} if new != skin else got


def _deep(colour: str) -> str:
    """Lights are drawn on top of themselves in the game, which turns a pale colour white; this one still reads as itself."""
    import colorsys
    h, l, sat = colorsys.rgb_to_hls(*(int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    if sat < .25:                                     # white lights are white
        return colour
    return "#%02X%02X%02X" % tuple(round(255 * k) for k in colorsys.hls_to_rgb(h, min(l, .42), max(sat, .85)))


def _dressed(got: dict, seen: dict) -> dict:
    """A design wearing what was read from the picture."""
    from core import suit_reader
    names = {"p": "primary", "s": "secondary", "a": "accent", "d": "dark", "g": "glow", "1": "colour1", "2": "colour2", "3": "colour3"}
    tones = dict(seen["palette"])
    new = got.pop("recolour", None)
    for k, v in new.items() if isinstance(new, dict) else ():
        if k in names and str(v).startswith("#"):
            tones[k] = str(v)
    skin = seen["skin"]
    out = {**got, **{names[k]: tones.get(k) or tones["p"] for k in names if k != "g"}, "skin": skin, "frame": seen["frame"], "pattern": "plain"}
    out["glow"] = _deep(tones["g"]) if "g" in tones else got.get("glow") or "#DDEEFF"
    # for a Skyforge that doesn't know skins yet, and for limbs the picture doesn't show
    out.update(face=skin["head_front"][2:16], chest=skin["body_front"], back=skin["body_back"])
    whole = {k: suit_reader.common("".join(v)) for k, v in skin.items()}
    body = whole["body_front"]
    out["shell"] = {"head": whole["head_side"], "body": body, "waist": suit_reader.common("".join(skin["body_front"][18:])),
                    "arms": whole.get("arm_front", body), "legs": whole.get("leg_front", body),
                    "boots": suit_reader.common("".join(skin["leg_front"][12:])) if "leg_front" in skin else body}
    out["parts"] = got.get("parts") if isinstance(got.get("parts"), list) else []
    return out


def _checked(spec: dict, picture, request: str, probe=None) -> dict:
    """Let the designer see what it made beside the picture, once, and put right what is off."""
    from core import gemini, suit_preview, suit_reader
    try:
        drawn = suit_preview.sheet(spec)
        parts = {str(i): p for i, p in enumerate(spec["parts"])}
        if spec.get("skin"):
            rest, rules = {}, (_PLATES[_PLATES.index("Units are"):_PLATES.index("If the player asked")]
                               + "\nThe paint on the body itself was copied from the picture and is right; correct only the plates.")
        else:
            rest = {k: spec[k] for k in ("primary", "secondary", "accent", "dark", "glow", "colour1", "colour2", "colour3", "frame", "shell", "face", "chest", "back") if k in spec}
            rules = _SCRATCH[_SCRATCH.index("A paint is"):_SCRATCH.index("Work from large")]
        fix = gemini.as_json([_LOOK % (json.dumps({**rest, "parts": parts}), rules, request), picture, drawn], tier=gemini.SMART, timeout_ms=70000)
        if not isinstance(fix, dict):
            return spec
        new = suit_reader.tidy(corrected(spec, fix), probe=probe)
        # a correction that moves it away from the picture is not one
        return new if not spec.get("skin") or suit_reader.likeness(new) >= suit_reader.likeness(spec) - .02 else spec
    except Exception as e:                            # the first version is still a suit
        print(f"[Suit] couldn't check the design: {e}")
        return spec


def summary(kind: str, spec: dict) -> str:
    """What was made, for the assistant to tell them about in its own words."""
    powers = [spec] if kind == "mechanic" else [p for p in spec.get("powers") or [] if isinstance(p, dict)]
    parts = [str(spec["story"])] if spec.get("story") else []
    if spec.get("note"):
        parts.append(str(spec["note"]))
    if kind == "core" and isinstance(spec.get("suit"), dict):
        parts.append(f"Its nano suit: {summary('suit', spec['suit'])}")
    if powers:
        parts.append("Powers: " + "; ".join(
            f"{p.get('name')} ({TRIGGERS.get(str(p.get('trigger')), 'on its key')}: {', '.join(map(str, p.get('effects') or []))})" for p in powers))
    return " ".join(parts)
