"""Run the Skyforge suit in Minecraft: status, flight, weapons, suit changes."""

ORDERS = ("fly", "up", "down", "land", "go", "ahead", "stop", "suit_up", "store", "core", "nano", "visor",
          "night_vision", "scan", "lock", "fire", "missile", "lance", "weapon", "form", "roll", "navigate")

PLUGIN = {
    "name": "suit",
    "description": (
        "The armoured suit the user wears in Minecraft; you are its on-board assistant. Use it for anything about the "
        "suit, the flight or what is around them in the game. Always call it for readings; never guess them. "
        "action: status (power, health, missiles, hostiles near, position) | connect | disconnect (the suit link) | "
        "fly (what=on/off) | up / down (amount=blocks) | land | ahead (amount=blocks) | go (what=saved place, or x and z) | "
        "mark (what=name: save this spot, e.g. home) | places | stop (stop autopilot and firing) | "
        "suit_up (what=suit name, empty for the last stored) | store (take the suit off) | core (fit or remove the power core) | "
        "nano (nano suit on or off) | visor (what=open/close) | night_vision (what=on/off) | scan (what=on/off) | "
        "lock (target what they look at) | fire (amount=seconds) | missile | lance | weapon (what=pulse, beam, flame, rotary) | "
        "form (what=blade, shield, cannon, maul, pods, standard) | roll (what=left/right) | navigate (what=planet, from orbit). "
        "You can also make new gear while they play. design (what=suit, core or mechanic; request=everything they asked for, in their words): "
        "invents it and builds it straight away. To make a suit FROM SCRATCH from a picture, use design with picture= where the picture is: "
        "file (they dropped it on the app or sent it from the phone), clipboard, screen, camera, or a file path; put the changes they want in request. "
        "scratch=true makes a brand new body from words alone. Those are built by the Suit Printer, a machine in the game that prints the suit | "
        "print (what=name: print a designed suit in the machine) | change (what=name of a designed one, request=what to change, picture= if they give a new one) | "
        "build (what=name: put a designed suit on them, or fit a core or mechanic) | unfit (what=mechanic) | "
        "remove (what=exact name) | designs (what has been made) | power (what=name of a suit power to use) | forge (open the in-game forge screen). "
        "Before design or change say one short line like 'Designing it now', because it takes a few seconds, or up to a minute from a picture. "
        "Fire weapons only when the user asks. Reply in one short sentence: they are mid-flight."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "one of the actions above"},
            "what": {"type": "STRING", "description": "on/off, a name, a weapon, a side"},
            "amount": {"type": "NUMBER", "description": "blocks or seconds"},
            "request": {"type": "STRING", "description": "for design and change: everything the user asked for"},
            "picture": {"type": "STRING", "description": "for design and change: file, clipboard, screen, camera, or a path"},
            "scratch": {"type": "BOOLEAN", "description": "for design: a brand new body shape instead of a stock one"},
            "x": {"type": "NUMBER", "description": "for go"},
            "z": {"type": "NUMBER", "description": "for go"},
        },
        "required": ["action"],
    },
    "tier": "core",
    "brief": "Run the user's Minecraft armour suit: status, flight, weapons, and designing new suits, cores and mechanics.",
}


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def run(parameters: dict, player=None, session_memory=None) -> str:
    from core import suitlink
    p = parameters or {}
    action = str(p.get("action") or "status").strip().lower().replace(" ", "_")
    what = str(p.get("what") or "").strip()
    dropped = str(getattr(player, "current_file", None) or "")
    try:
        if action in ("connect", "disconnect"):
            show = getattr(player, "suit_link", None)
            if not callable(show):
                return "That needs the main window."
            show(action == "connect")
            return ("Connecting; the panel on screen shows how it is going." if action == "connect"
                    else "Suit disconnected.")
        if action == "status":
            seen = suitlink.state()
            if not seen:
                return suitlink.order("status")          # says why there is nothing
            if not seen.get("world"):
                return "Minecraft is connected, but they aren't in a world."
            seen.pop("where", None)
            return "; ".join(f"{k.replace('_', ' ')}: {', '.join(v) or 'none' if isinstance(v, list) else v}"
                             for k, v in seen.items())
        if action == "mark":
            return suitlink.mark(what)
        if action == "places":
            return "Saved places here: " + (", ".join(suitlink.places()) or "none") + "."
        if action == "go":
            return suitlink.go(what, _number(p.get("x")), _number(p.get("z")))
        if action in ("design", "create", "make"):
            return suitlink.design(what, str(p.get("request") or ""), str(p.get("picture") or ""), dropped,
                                   str(p.get("scratch")).lower() == "true")
        if action in ("change", "edit"):
            return suitlink.change(what, str(p.get("request") or ""), str(p.get("picture") or ""), dropped)
        if action in ("build", "print", "unfit", "remove", "power"):
            return suitlink.forge({"op": action, "name": what})
        if action in ("designs", "forge"):
            return suitlink.forge({"op": "open" if action == "forge" else "list"})
        if action not in ORDERS:
            return "The suit can do: status, mark, places, design, change, build, print, unfit, remove, designs, power, forge, " + ", ".join(ORDERS) + "."
        return suitlink.order(action, what, _number(p.get("amount")) or 0)
    except Exception as e:
        return f"The suit link had a problem: {e}"
