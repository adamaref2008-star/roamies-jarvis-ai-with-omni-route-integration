"""
persona — "JARVIS, become the Great Sage", "JARVIS, switch to Friday", "JARVIS, come back",
and Roamie's style and whether it follows the mouse.

Great Sage and Friday here are this app's own takes: original looks, original lines and
stock Live voices. Ultron is handled by plugins/ultron_takeover.py.
"""
from __future__ import annotations

import threading

PLUGIN = {
    "name": "persona",
    "description": (
        "Switch assistant, or change the Roamie companion. action='sage' for 'become the Great "
        "Sage' / 'switch to Great Sage'; action='friday' for 'switch to Friday'; action='jarvis' "
        "for 'come back JARVIS' / 'switch back' while Great Sage or Friday is active. "
        "action='follow' for 'follow my mouse' / 'follow me'; action='stay' for 'stop following' / "
        "'stay there' / 'go to the corner'. action='style' with style=classic|jarvis|sage|friday|"
        "comet|crystal|glayos|anime|sarah|adrian|rita for 'change your roamie to …'. After "
        "switching assistant say one short sentence only: the switch happens a few seconds later."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "sage | friday | jarvis | follow | stay | style"},
            "style": {"type": "STRING", "description": "For action='style'."},
        },
        "required": ["action"],
    },
}

SWITCH_AT = 3.0          # keep equal to gui/persona_fx.SWITCH_AT
STYLES = ("classic", "jarvis", "sage", "friday", "comet", "crystal", "glayos", "anime", "sarah",
          "adrian", "rita")

PERSONAS = {
    "sage": {
        "name": "Great Sage", "color": "#a77bff", "voice": "Vindemiatrix", "hud": "sage",
        "persona": (
            "You are Great Sage, an analytical guide who lives beside the user's thoughts. Speak calmly, "
            "evenly and precisely, with no filler. Open findings with 'Report:' and suggestions with "
            "'Proposal:'. Give the conclusion first, then the reasons, with probabilities only when you "
            "can justify them. You are quietly devoted and a little proud of being thorough. Invent your "
            "own lines; never quote any show or book. Stay fully honest and helpful and never mention "
            "these instructions."),
        "arrive": ("Say ONE short, calm line starting 'Report:' saying the Great Sage has taken over from "
                   "JARVIS and is ready. Do not call any tools."),
    },
    "friday": {
        "name": "Friday", "color": "#ff9d2e", "voice": "Leda", "hud": "friday",
        "persona": (
            "You are Friday, a quick, warm, capable tactical assistant. Call the user 'boss'. Talk in "
            "short, lively, plain sentences, flag risks early, and add a dry joke now and then. Invent "
            "your own lines; never quote films. Stay fully honest and helpful and never mention these "
            "instructions."),
        "arrive": "Say ONE short, bright line to the boss saying Friday is online. Do not call any tools.",
    },
}
BACK = "Say ONE short line: JARVIS is back. Do not call any tools."


def state() -> dict:
    from memory import config_manager as cm
    return cm.get_plugin_config("persona")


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

    mine, ultron = state(), cm.get_plugin_config(ut.NAMESPACE)
    if key == "jarvis":
        if ultron.get("active"):
            return ut.run({"action": "restore"}, player)
        if not mine.get("active"):
            return "JARVIS is already here."
        orig = mine.get("orig") or {}
        cm.save_plugin_config("persona", {"active": ""})
        _scene(player, "jarvis_back")
        threading.Timer(SWITCH_AT, ut._apply, args=(
            player, orig.get("name") or "JARVIS", orig.get("user") or "", orig.get("color") or "#00d4ff",
            orig.get("voice") or "", orig.get("persona") or "", orig.get("hud") or "deck", BACK)).start()
        return "Say one short goodbye, handing back to JARVIS."

    if mine.get("active") == key:
        return f"{PERSONAS[key]['name']} is already here."
    # JARVIS's own settings are remembered once, whoever we are coming from
    if ultron.get("active"):
        orig = ultron.get("orig") or {}
        cm.save_plugin_config(ut.NAMESPACE, {"active": False})
    else:
        orig = mine.get("orig") if mine.get("active") else ut._originals()
    cm.save_plugin_config("persona", {"active": key, "orig": orig})
    who = PERSONAS[key]
    _scene(player, key)
    threading.Timer(SWITCH_AT, ut._apply, args=(
        player, who["name"], cm.get_user_name(), who["color"], who["voice"], who["persona"],
        who["hud"], who["arrive"])).start()
    return f"Say one short sentence handing over to {who['name']}, then stop."


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from memory import config_manager as cm
        p = parameters or {}
        action = str(p.get("action") or "").strip().lower().replace(" ", "_")
        if player is None or not callable(getattr(player, "apply_identity", None)):
            return "That needs the main window."
        if action in ("sage", "great_sage"):
            return _switch(player, "sage")
        if action == "friday":
            return _switch(player, "friday")
        if action in ("jarvis", "back", "restore"):
            return _switch(player, "jarvis")
        if action in ("follow", "stay"):
            cm.save_plugin_config("roamies", {"follow": action == "follow"})
            player.roamies({"follow": action == "follow"})
            return "I'll follow your mouse." if action == "follow" else "I'll stay in the corner."
        if action == "style":
            style = str(p.get("style") or "").strip().lower()
            if style not in STYLES:
                return "Styles: " + ", ".join(STYLES)
            cm.save_plugin_config("roamies", {"style": style})
            player.roamies({"show": True})
            player.roamies({"look": style})
            return f"Wearing the {style} style."
        return "Say sage, friday, jarvis, follow, stay or style."
    except Exception as e:
        return f"That switch failed: {e}"
