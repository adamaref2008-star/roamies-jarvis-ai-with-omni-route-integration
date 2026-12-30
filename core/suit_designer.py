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
"pattern": "plain" | "stripes" | "panels" | "camo" | "circuit" | "scales" | "fade",
"power", "recharge", "speed", "agility", "armour", "damage": 1-10 each (5 is an ordinary suit; give it weak points as well as strong ones),
"punch", "run", "jump": 0-10 extra, "size": 0.6-1.6 (1 is normal), "weapons": 1-4 of ["pulse", "beam", "flame", "rotary"],
"missiles": 0-16, "homing": bool, "lance": bool (big chest beam), "ice_proof": bool (flies high without icing), "space": 0-4,
"arrival": "sequence" | "remote" | "case" (how it flies onto them), "powers": [2 to 4 powers]}}
{_COLOURS}
{_POWER}""",
    "core": f"""{{"name": "1-3 words", "story": "one short sentence", "tier": 1-4 (3 runs every suit), "colour": colour,
"capacity": 0.5-4 (times the suit's energy), "recharge": 0.5-5, "cooling": 0-5, "powers": [0 to 2 powers]}}
A core should lean one way: a huge slow one, a small one that refills fast, and so on.
{_COLOURS}
{_POWER}""",
    "mechanic": _POWER + "\nReply with one power."}


def _words(table: dict) -> str:
    return ", ".join(f"{k} ({v})" if v else k for k, v in table.items())


def prompt(kind: str, request: str, old: dict | None = None, taken: str = "") -> str:
    task = (f"Change this {kind}: {json.dumps(old)}\nReply with a JSON object holding only the fields that change. "
            "If powers change, give the whole new list of powers." if old else
            f"Design one {kind}. Reply with one JSON object of this shape.")
    return (f"You design powered armour for a Minecraft mod.\n{task}\n\n{_SHAPES[kind]}\n\n"
            f"BODIES: {_words(BODIES)}\nTRIGGERS: {_words(TRIGGERS)}\nEFFECTS: {_words(EFFECTS)}\n"
            f"Already used names: {taken or 'none'}\n\n"
            "Follow what the player asked for exactly where they were specific, and be inventive where they weren't. "
            "Make it an original design with its own name and colours, not one from a film, comic or game; if they name one, "
            "keep the feel of it (fast, heavy, stealthy) and invent the rest. If they gave a name of their own, use it.\n\n"
            f"The player asked: {request}\n\nJSON only.")


def design(kind: str, request: str, old: dict | None = None, taken: str = "") -> dict | None:
    """A design as the mod's own fields, or None if no model answered with one."""
    from core import gemini
    for tier in (gemini.SMART, gemini.FAST):
        got = gemini.as_json(prompt(kind, request, old, taken), tier=tier, timeout_ms=25000)
        if isinstance(got, list) and got:
            got = got[0]
        if isinstance(got, dict) and isinstance(got.get(kind), dict):
            got = got[kind]
        if isinstance(got, dict) and (old or got.get("name")):
            if kind == "mechanic" and not old and not got.get("effects"):
                continue
            return got
    return None


def summary(kind: str, spec: dict) -> str:
    """What was made, for the assistant to tell them about in its own words."""
    powers = [spec] if kind == "mechanic" else [p for p in spec.get("powers") or [] if isinstance(p, dict)]
    parts = [str(spec["story"])] if spec.get("story") else []
    if powers:
        parts.append("Powers: " + "; ".join(
            f"{p.get('name')} ({TRIGGERS.get(str(p.get('trigger')), 'on its key')}: {', '.join(map(str, p.get('effects') or []))})" for p in powers))
    return " ".join(parts)
