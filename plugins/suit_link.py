"""Run the Skyforge suit in Minecraft: status, flight, weapons, suit changes."""

ORDERS = ("fly", "up", "down", "land", "go", "ahead", "stop", "suit_up", "store", "core", "nano", "visor",
          "night_vision", "scan", "lock", "fire", "missile", "lance", "weapon", "form", "part", "roll", "autopilot", "remote", "guardian", "attack", "autobuild", "planet", "map")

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
        "lock (target what they look at) | fire (amount=seconds) | missile | lance | weapon (what=pulse, cutting, flame, rotary; and only in a NANO suit an arm blaster: palm, precision, plasma, rapid, particle, burst, beam; what it turns into: arm cannon, blade, twin blades, blade and shield, bow, twin blasters, rotary barrels, floating guns; transform; or on the shoulder: shoulder missiles, shoulder blaster, shoulder cannon, shoulder turret, shoulder interceptor, shoulder none) | "
        "form (NANO suits only, what the arm turns into: what=arm cannon, blade, twin blades, blade and shield, bow, twin blasters, rotary barrels, floating guns, standard; empty for the next one) | "
        "part (NANO suits only, rebuilds the arm weapon; empty says what is on it. what=compact, extended, heavy or split for the barrel; quick cell, large cell or twin cells; fins, coolant or open housing; focus lens, arc, graviton or concussion for the muzzle; "
        "stable, high output, precision core, overdrive, experimental or unstable for the core; open sights, marker or guided; or 'standard barrel' and so on) | roll (what=left/right) | "
        "remote (what=on/off: fly a normal suit that is standing somewhere while they stay where they are; it needs a Remote Module in it) | "
        "guardian (what=on/off: a suit comes by itself when they fall or drop below half health) | attack (what=on/off: may the autopilot fight) | autobuild (what=on/off: may the autopilot build) | "
        "autopilot (what=on/off: the NANO suit plays by itself: hunts hostile mobs, eats, picks things up, patrols. Nano suits only, and it needs an Autopilot Module in the suit) | "
        "planet (what=Moon, Mars, Venus, Mercury, Glacio or Earth: flies them there by itself, take-off to landing; needs Ad Astra) | map (open the star map). "
        "build_house (what=hut, cabin, house, villa or tower; size=small/medium/large; material=a wood, or stone; amount=how many): the nano suit builds it "
        "by itself, also while they are away; it fells wild trees for wood. what=pause, continue or cancel steers that. Any wish for a building goes here, not to design. "
        "schematic (what=file name or path, empty for the file they just gave; place=choose lets them line it up in the game, place=auto finds a spot when they are away "
        "or don't care): copies a .schem, .schematic, .litematic or .nbt file block for block. "
        "remind (request=what to bring up, amount=minutes, or what=night, morning, home, hungry, land or planet) | reminders | forget (what=words of one, empty for all). "
        "You can also make new gear while they play. design (what=suit, core or mechanic; request=everything they asked for, in their words): "
        "invents it and builds it straight away. A core can have its own matching nano suit living inside it: when they want that, use what=core and say so in request. "
        "They wear it as a heart (right-click), X suits up, holding R folds it away (holding R also gets them out of any other suit, which stays standing until X calls it). To make a suit FROM SCRATCH from a picture, use design with picture= where the picture is: "
        "file (they dropped it on the app or sent it from the phone), clipboard, screen, camera, or a file path; put the changes they want in request. "
        "scratch=true makes a brand new body from words alone. Those are built by the Suit Printer, a machine in the game that prints the suit | "
        "print (what=name: print a designed suit in the machine) | change (what=name of a designed one, request=what to change, picture= if they give a new one) | "
        "build (what=name: put a designed suit on them, or fit a core or mechanic) | unfit (what=mechanic) | "
        "party (the House Party Protocol, needs a Legion Core: every suit they own comes and fights. what=on to call them, that to attack what the player looks at, a creature name such as zombie, all for everything hostile, off to send them home) | "
        "remove (what=exact name) | designs (what has been made; twenty-two come with the mod and can be built by name: Apogee the red and gold space nano suit, Aurelian the serious dark red and gold nano suit with blue eyes that sleeps in the round Aurelian Reactor, Meridian the flagship, Tinpot scrap brawler, Carryall unpacks from a case, Overbright lightning, Armiger armoury, Halyard dock crane, Lanternmoth wings, Duskglass stealth, Broadside heavy guns, Swiftlet speed, Farside space, Patchwork thrown pieces, Monolith giant; serious dark ones: Vesper, Harrow, Halcyon, Requiem; red and gold with blue eyes and a round core: Cardinal, Vermeil, Sunder) | power (what=name of a fitted module or mechanic to use; suits and cores have no powers of their own, each suit has three slots: Tether, Blackout, Rime Charge, Torch, Hush, Shade, Lodestone, Cutter, Dazzle, Hornet Rack, Scale (shrinks them; to become a giant they hold crouch while it is used; use it again for normal size), Mirage decoys, Grip (lifts a creature, use again to throw), Edge wrist blades, Blink teleport; they craft modules and discs and right-click to fit up to three; a Mender Disc repairs the suit, Upgrade Kits raise its level up to 4). Scrap and Flux cores slowly poison the wearer (core_toxin_percent in status; core sickness from 50); a Core Flush drink cures it, taking the suit off lets it fade, Star and Prism cores are clean | forge (open the in-game forge screen). "
        "Before design or change say one short line like 'Designing it now', because it takes a few seconds, and from a picture or from scratch one to three minutes, in the background; you will be told when it is done. "
        "Fire weapons only when the user asks. Reply in one short sentence: they are mid-flight."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "one of the actions above"},
            "what": {"type": "STRING", "description": "on/off, a name, a weapon, a side"},
            "amount": {"type": "NUMBER", "description": "blocks or seconds"},
            "request": {"type": "STRING", "description": "for design and change: everything the user asked for; for remind: what to remind them of"},
            "picture": {"type": "STRING", "description": "for design and change: file, clipboard, screen, camera, or a path"},
            "scratch": {"type": "BOOLEAN", "description": "for design: a brand new body shape instead of a stock one"},
            "size": {"type": "STRING", "description": "for build_house: small, medium or large"},
            "material": {"type": "STRING", "description": "for build_house: oak, spruce, birch, stone..."},
            "place": {"type": "STRING", "description": "for schematic: choose or auto"},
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
        if action in ("design", "create", "make", "change", "edit"):
            fresh = action in ("design", "create", "make")
            words, look, scratch = str(p.get("request") or ""), str(p.get("picture") or ""), str(p.get("scratch")).lower() == "true"
            job = (suitlink.design, what, words, look, dropped, scratch) if fresh else (suitlink.change, what, words, look, dropped)
            if not (look or fresh and scratch) or not suitlink.linked():
                return job[0](*job[1:])
            if look:                                  # say at once if there is no picture to work from
                seen, wrong = suitlink.picture(look, dropped)
                if seen is None:
                    return wrong
                if look.lower() in ("clipboard", "screen", "camera"):
                    import tempfile
                    from pathlib import Path
                    keep = Path(tempfile.gettempdir()) / "suit-picture.png"     # it may show something else in a minute
                    seen.save(keep)
                    job = (*job[:3], str(keep), *job[4:])
            return suitlink.in_background(*job)
        if action in ("build", "print", "unfit", "remove", "power"):
            return suitlink.forge({"op": action, "name": what})
        if action in ("designs", "forge"):
            return suitlink.forge({"op": "open" if action == "forge" else "list"})
        if action in ("build_house", "house"):
            return suitlink.house(what, str(p.get("size") or ""), str(p.get("material") or ""), _number(p.get("amount")) or 1)
        if action == "party":
            return suitlink.forge({"op": "party", "name": what or "on"})
        if action == "schematic":
            return suitlink.schematic(what, dropped, str(p.get("place") or "").lower() == "auto")
        if action == "remind":
            return suitlink.remind(str(p.get("request") or ""), _number(p.get("amount")) or 0, what)
        if action == "reminders":
            return "Reminders: " + ("; ".join(suitlink.reminders()) or "none") + "."
        if action == "forget":
            return suitlink.forget(what)
        if action == "navigate":
            action = "planet"
        if action not in ORDERS:
            return "The suit can do: status, mark, places, design, change, build, print, build_house, schematic, unfit, remove, designs, power, forge, party, remind, reminders, forget, " + ", ".join(ORDERS) + "."
        return suitlink.order(action, what, _number(p.get("amount")) or 0)
    except Exception as e:
        return f"The suit link had a problem: {e}"
