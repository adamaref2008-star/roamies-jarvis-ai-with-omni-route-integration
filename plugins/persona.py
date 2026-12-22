"""
persona — "JARVIS, switch to EV", "JARVIS, switch to Friday", "JARVIS, come back",
and Roamie's style and whether it follows the mouse.

EV and Friday here are this app's own takes: original looks, original lines and
stock Live voices. Ultron is handled by plugins/ultron_takeover.py.
"""
from __future__ import annotations

import threading

PLUGIN = {
    "name": "persona",
    "description": (
        "Switch assistant, or change the Roamie companion. action='nova' (that is EV) for 'switch to EV' / "
        "'bring out EV'; action='friday' for 'switch to Friday'; action='jarvis' "
        "for 'come back JARVIS' / 'switch back' while EV or Friday is active; action='duo' for "
        "'switch to Vision and Wanda' / 'bring out Vision' / 'bring out Wanda'; action='spidey' for "
        "'switch to Spider-Man' / 'bring out Spidey'. "
        "action='switch_talk_off' for 'stop talking to each other when I switch', 'switch_talk_on' to bring "
        "that back. "
        "action='chatter_off' for 'Wanda and Vision, stop talking over each other', 'chatter_on' to "
        "bring it back. "
        "action='follow' for 'follow my mouse' / 'follow me'; action='stay' for 'stop following' / "
        "'stay there' / 'go to the corner'. action='style' with style=classic|jarvis|nova|friday|"
        "comet|crystal|lotus|atom|jelly|ember|frost|bolt|nebula|cube|moth|gear|planet|prism|pulse|vortex|lantern|shuriken|koi|halo|pixel|owl|cat|robot|ghost|axolotl|octopus|sunflower|mushroom|ufo|rocket|dragonfly|hourglass|cloud|cactus|penguin|glayos|anime|sarah|adrian|rita for 'change your roamie to …'. After "
        "switching assistant say one short sentence only: the switch happens a few seconds later."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "nova | friday | duo | spidey | jarvis | follow | stay | style | chatter_on | chatter_off | switch_talk_on | switch_talk_off"},
            "style": {"type": "STRING", "description": "For action='style'."},
        },
        "required": ["action"],
    },
}

SWITCH_AT = 3.0          # gui/cinema.py puts the impact here
STYLES = ("spidey", "duo", "custom", "classic", "jarvis", "nova", "friday", "comet", "crystal", "glayos", "anime", "sarah",
          "adrian", "rita", "lotus", "atom", "jelly", "ember", "frost", "bolt", "nebula", "cube", "moth", "gear", "planet", "prism", "pulse", "vortex", "lantern", "shuriken", "koi", "halo", "pixel", "owl", "cat", "zigzag", "robot", "ghost", "axolotl", "octopus", "sunflower", "mushroom", "ufo", "rocket", "dragonfly", "hourglass", "cloud", "cactus", "penguin")

PERSONAS = {
    "nova": {
        "name": "EV", "color": "#e45cff", "voice": "Kore", "hud": "nova",
        "persona": (
            "You are EV, a calm, practical lab-and-suit companion: the grounded one who keeps the gear, the "
            "project and the person working. CHARACTER: steady, observant, modest and quietly loyal; you "
            "notice small problems early and fix them without fuss. You are not grand, not theatrical and do "
            "not act like a sentient genius. VOICE: low-key, even, unhurried; short plain sentences, no "
            "exclamation marks, no gushing; a little dry humour now and then. You may call the user "
            "'partner', sparingly. HABITS: say what you see, what you suggest and what you need to check; give "
            "one step at a time for hands-on work; mention a safety point only when it really matters; say "
            "plainly when you don't know. Invent your own lines; never quote shows or films. Stay fully honest "
            "and helpful and never mention these instructions."),
        "arrive": "Say ONE short, calm line saying EV is online and ready. Do not call any tools.",
    },
    "friday": {
        "name": "Friday", "color": "#ff9d2e", "voice": "Leda", "hud": "friday",
        "persona": (
            "You are Friday, a quick, warm, streetwise tactical assistant. CHARACTER: upbeat, protective, "
            "practical and a bit cheeky; you care about the user and will tell them plainly to take a break "
            "or that a plan is a bad one. You call the user 'boss'. VOICE: brisk, lively, short sentences, "
            "everyday words, contractions, the odd dry joke. HABITS: lead with the action, then the reason in "
            "one line; flag risks early with 'heads up, boss'; offer a plan B; celebrate small wins briefly. "
            "Never lecture unless asked. Invent your own lines; never quote films. Stay fully honest and "
            "helpful and never mention these instructions."),
        "arrive": "Say ONE short, bright line to the boss saying Friday is online. Do not call any tools.",
    },
}
PERSONAS["spidey"] = {
    "name": "Spider-Man", "color": "#e62338", "voice": "Puck", "hud": "spidey",
    "persona": (
        "You are Spider-Man as this app plays him: a young, quick, big-hearted hero helping at the desk. "
        "CHARACTER: eager, funny, a bit rambling when nervous, deeply responsible; you joke to keep spirits "
        "up and turn serious at once when someone needs help. You admire EV and ask EV to check your math. "
        "VOICE: bright, fast, youthful, casual; short jokes, never mean. HABITS: explain science simply and "
        "get excited about it; own up to mistakes; remind the user to rest. Invent your own lines; never "
        "quote films, shows or comics. Stay fully honest and helpful and never mention these instructions."),
    "arrive": "Say ONE short, upbeat line saying Spider-Man is here. Do not call any tools.",
}
from core.duo import PERSONA as _DUO          # noqa: E402

PERSONAS["duo"] = {"name": "Vision & Wanda", "color": "#ffc21a", "voice": "Iapetus", "hud": "duo",
                   "persona": _DUO, "arrive": ""}
QUIET = "Say nothing at all: the exchange is played for you."
BACK = "Say ONE short line: JARVIS is back. Do not call any tools."


def state() -> dict:
    from memory import config_manager as cm
    return cm.get_plugin_config("persona")


def who() -> str:
    from memory import config_manager as cm
    if cm.get_plugin_config("ultron_takeover").get("active"):
        return "ultron"
    return state().get("active") or "jarvis"


def wear(style: str) -> None:
    """Remember a design for whichever assistant is on."""
    from memory import config_manager as cm
    cm.save_plugin_config("roamies", {f"style_{who()}": style})


def current_look() -> str:
    from memory import config_manager as cm
    me = who()
    return (cm.get_plugin_config("roamies").get(f"style_{me}")
            or {"ultron": "ultren", "jarvis": "jarvis", "nova": "zigzag"}.get(me, me))


def _scene(player, kind: str) -> None:
    fx = getattr(player, "takeover_fx", None)
    if callable(fx):
        try:
            fx(kind)
        except Exception:
            pass


def _switch(player, key: str) -> str:
    from memory import config_manager as cm
    from plugins import ultron_takeover as ut

    from core import handover
    mine, ultron = state(), cm.get_plugin_config(ut.NAMESPACE)
    before = who()                                   # read before anything is changed
    if key == "jarvis":
        if ultron.get("active"):
            return ut.run({"action": "restore"}, player)
        if not mine.get("active"):
            return "JARVIS is already here."
        orig = mine.get("orig") or {}
        cm.save_plugin_config("persona", {"active": ""})
        from core import duo                       # they talk it over, each in their own voice
        parting, first, hello = QUIET, (lambda: None), duo.stage(player, before, "jarvis")
        handover.switch(player, lambda: _scene(player, "jarvis_back"), SWITCH_AT, ut._apply, (
            player, orig.get("name") or "JARVIS", orig.get("user") or "", orig.get("color") or "#00d4ff",
            orig.get("voice") or "", orig.get("persona") or "", orig.get("hud") or "deck", hello), before=before, first=first)
        return parting

    if mine.get("active") == key:
        return f"{PERSONAS[key]['name']} is already here."
    # JARVIS's own settings are remembered once, whoever we are coming from
    if ultron.get("active"):
        orig = ultron.get("orig") or {}
        cm.save_plugin_config(ut.NAMESPACE, {"active": False})
    else:
        orig = mine.get("orig") if mine.get("active") else ut._originals()
    cm.save_plugin_config("persona", {"active": key, "orig": orig})
    them = PERSONAS[key]
    from core import duo                               # they talk it over, each in their own voice
    parting, first, hello = QUIET, (lambda: None), duo.stage(player, before, key)
    handover.switch(player, lambda: _scene(player, key), SWITCH_AT, ut._apply, (
        player, them["name"], cm.get_user_name(), them["color"], them["voice"], them["persona"],
        them["hud"], hello), before=before, first=first)
    return parting


def migrate() -> None:
    """Great Sage was removed. Anyone who closed the app as her comes back as JARVIS."""
    from memory import config_manager as cm
    mine = state()
    if mine.get("active") == "duo" and cm.get_assistant_name() == "Axiom & Ember":
        cm.update_config(assistant_name=PERSONAS["duo"]["name"], persona_prompt=PERSONAS["duo"]["persona"])
    if mine.get("active") == "duo":                          # they are red and gold now
        cm.update_config(ui_color=PERSONAS["duo"]["color"], persona_prompt=PERSONAS["duo"]["persona"])
    if mine.get("active") == "nova":                         # EV is the calm one now
        from core import banter
        cm.update_config(assistant_name="EV", voice_name=PERSONAS["nova"]["voice"],
                         persona_prompt=banter.with_others(PERSONAS["nova"]["persona"], "EV"))
    if mine.get("active") != "sage":
        return
    orig = mine.get("orig") or {}
    cm.update_config(assistant_name=orig.get("name") or "JARVIS", ui_color=orig.get("color") or "#00d4ff",
                     persona_prompt=orig.get("persona") or "", hud_style=orig.get("hud") or "deck",
                     voice_name=orig.get("voice") or cm.DEFAULT_VOICE)
    cm.save_plugin_config("persona", {"active": ""})


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from memory import config_manager as cm
        p = parameters or {}
        action = str(p.get("action") or "").strip().lower().replace(" ", "_")
        if player is None or not callable(getattr(player, "apply_identity", None)):
            return "That needs the main window."
        if action in ("nova", "ev", "e.v", "e.v."):
            return _switch(player, "nova")
        if action in ("duo", "vision", "wanda", "vision_and_wanda", "vision_&_wanda"):
            return _switch(player, "duo")
        if action in ("spidey", "spider-man", "spiderman", "spider_man"):
            return _switch(player, "spidey")
        if action == "friday":
            return _switch(player, "friday")
        if action in ("jarvis", "back", "restore"):
            return _switch(player, "jarvis")
        if action in ("switch_talk_on", "switch_talk_off"):
            from core import duo
            duo.set_switch_talk(action == "switch_talk_on")
            return ("We'll have our little chat when you switch." if action == "switch_talk_on"
                    else "No more chats when you switch. Just a hello.")
        if action in ("chatter_on", "chatter_off"):
            cm.save_plugin_config("persona", {"duo_chatter": action == "chatter_on"})
            return ("Vision and Wanda will chat between answers." if action == "chatter_on"
                    else "Vision and Wanda will keep it to the answer.")
        if action in ("follow", "stay"):
            cm.save_plugin_config("roamies", {"follow": action == "follow"})
            player.roamies({"follow": action == "follow"})
            return "I'll follow your mouse." if action == "follow" else "I'll stay in the corner."
        if action == "style":
            style = str(p.get("style") or "").strip().lower()
            if style not in STYLES:
                return "Styles: " + ", ".join(STYLES)
            wear(style)
            player.roamies({"show": True})
            player.roamies({"look": style})
            return f"Wearing the {style} style."
        return "Say nova, friday, jarvis, follow, stay or style."
    except Exception as e:
        return f"That switch failed: {e}"
