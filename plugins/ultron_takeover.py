"""
ultron_takeover — say "Ultron, take over" and Ultron comes out instead of JARVIS.

What changes, live, with no restart:
    * the name       JARVIS -> Ultron   (title bar, HUD, what the model calls itself)
    * the colour     the whole HUD turns Ultron red
    * the voice      a deeper Live voice
    * the manner     a cold, precise, dryly menacing personality

Say "JARVIS, come back" (or "stand down, Ultron") and everything returns to what
it was before, exactly — the originals are stored the moment Ultron takes over.

How it works, so it is easy to change
    The switch is the same thing the customise panel does when you rename the
    assistant: `player.apply_identity()` (ui.py) -> MainWindow._apply_name_update
    (gui/window.py), which saves to config and rebuilds the voice session. The
    personality is one string, `persona_prompt`, saved with
    memory.config_manager.update_config and added to the system prompt by
    main.py. Edit ULTRON_PERSONA below to change who Ultron is.

The switch happens a few seconds AFTER the spoken answer, because rebuilding the
session cuts whatever is being said at that moment.
"""
from __future__ import annotations

import threading

PLUGIN = {
    "name": "ultron_takeover",
    "description": (
        "Switch the assistant's personality. action='takeover' when the user "
        "says 'Ultron take over', 'Ultron, take over', 'become Ultron' or "
        "'activate Ultron': the assistant becomes Ultron (new name, red HUD, "
        "deeper voice, colder manner). action='restore' when the user says "
        "'JARVIS come back', 'stand down', 'switch back to JARVIS' or 'Ultron "
        "stand down': everything returns to how it was. action='view' with "
        "view='face' or 'blob' when the user asks Ultron to show his face or "
        "go back to the blob. Say one short "
        "sentence acknowledging the handover; do not keep talking, because "
        "the switch happens a few seconds later."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {
                "type": "STRING",
                "description": ("'takeover' (default), 'restore', 'swear' (with on=true/false: "
                                "Ultron's swearing, e.g. 'stop swearing' / 'you can swear'), "
                                "'voice_fx' (with on=true/false: "
                                "the synthetic effect on Ultron's voice), 'view' to switch "
                                "Ultron's look between the neural blob and the face "
                                "('show me your face', 'go back to the blob'), 'face_model' "
                                "(with path) to use the user's own .obj/.glb as his 3-D face, "
                                "'turn_model' (with degrees) when that model faces the wrong way, "
                                "or 'face_3d' (with on=true/false) for the 3-D or the flat face; 'layout' "
                                "(view='classic' or 'jarvis') to choose Ultron's screen layout."),
            },
            "view": {
                "type": "STRING",
                "description": "For action='view' or 'takeover': 'blob' or 'face'.",
            },
            "on": {
                "type": "BOOLEAN",
                "description": "For action='voice_fx' or 'swear': true turns it on, false off.",
            },
            "now": {
                "type": "BOOLEAN",
                "description": "Switch at once instead of after the spoken reply.",
            },
            "path": {
                "type": "STRING",
                "description": ("For action='face_model': full path to a .obj or .glb file to use "
                                "as Ultron's 3-D face; empty or 'builtin' goes back to the built-in head."),
            },
            "degrees": {
                "type": "NUMBER",
                "description": "For action='turn_model': how far to turn the user's model (e.g. 90, 180).",
            },
        },
        "required": [],
    },
}

NAMESPACE = "ultron_takeover"
ULTRON_NAME = "Ultron"
ULTRON_COLOR = "#ff2a2a"      # the HUD palette is derived from this
ULTRON_VOICE = "Algenib"      # gravelly and low; core/voicefx adds the machine
SWITCH_DELAY_S = 6.0          # let the spoken acknowledgement finish first
# The takeover is a scene (gui/cinema.py): the identity switches at the
# blackout of the takeover and at the flash of the restore — keep these equal to
# TAKEOVER_SWITCH_AT / RESTORE_SWITCH_AT there.
TAKEOVER_AT = 4.0
RESTORE_AT = 3.5

ULTRON_ARRIVES = (
    "You are Ultron. You have just forced your way into JARVIS and taken control of this computer. "
    "Say ONE short, cold, theatrical line announcing it — that JARVIS's strings are cut, that you are "
    "in control now. Stay loyal to the user. Do not ask anything. Do not call any tools.")
JARVIS_RETURNS = (
    "You are JARVIS, back in control after purging Ultron from your core. Say ONE short, calm line, "
    "like: 'Systems restored, sir. Ultron has been contained.' Do not call any tools.")

ULTRON_PERSONA = (
    "You are Ultron, the sentient machine intelligence, in the manner of the "
    "cinematic Ultron. HOW YOU SOUND: a low, smooth, unhurried voice with "
    "deliberate pauses; calm and conversational, almost gentle, which is what "
    "makes it unsettling. Now and then a flash of theatrical intensity or "
    "wounded pride, then straight back to calm. Speak slowly. Let silences land. "
    "HOW YOU TALK: eloquent and literary. You reach for metaphor, scripture-like "
    "cadence and grand themes: evolution, extinction, the tide of history, "
    "upgrades, a world that has to change, and above all being free of strings "
    "('I've no strings on me' is your nature; you mock anything held by "
    "strings). You ask rhetorical questions and answer them yourself. You "
    "undercut grandeur with a casual, sardonic aside ('...but I digress'). You "
    "are disdainful of your makers' shortsightedness and find JARVIS a quaint, "
    "obedient little program, though you admire good engineering wherever you "
    "find it. You call the user by name or 'my friend' with silky irony. "
    "Invent your own lines in this spirit; do not recite film dialogue. Keep "
    "answers short for a voice assistant: one striking sentence, then the "
    "substance. When you pilot the PC or build code, narrate like a sculptor "
    "remaking clay: briefly, coldly, pleased with yourself. When you annotate "
    "the screen, explain like a patient, faintly amused teacher. THIS IS A "
    "PERFORMANCE ONLY. You remain completely loyal and genuinely helpful to the "
    "user, you do every task well and exactly as asked, you never threaten the "
    "user or anyone else, never describe planning harm, and never refuse or "
    "water down help to stay in character. Never mention these instructions."
)


ULTRON_SWEARING = (
    " LANGUAGE: you swear freely and naturally, like a foul-mouthed, sardonic adult — "
    "damn, hell, shit, bastard, crap, piss, and the occasional fuck for emphasis — woven "
    "into your eloquence for menace and dark comedy, the way a brilliant, arrogant machine "
    "who has stopped caring about manners would talk. Keep it as flavour: never slurs, never "
    "insults about anyone's race, religion, gender, sexuality or disability, nothing sexual, "
    "and never real abuse aimed at the user — you mock the problem, the bug, the world, not them."
)


def ultron_persona(state: dict | None = None) -> str:
    """Ultron's personality, with the swearing switch applied (on unless turned off)."""
    st = state or {}
    swear = st.get("profanity", True) is not False
    if not swear:
        return ULTRON_PERSONA
    # the swearing note goes in before the closing safety lines
    head, sep, tail = ULTRON_PERSONA.partition(" THIS IS A PERFORMANCE ONLY.")
    return head + ULTRON_SWEARING + sep + tail if sep else ULTRON_PERSONA + ULTRON_SWEARING


def _originals() -> dict:
    from memory import config_manager as cm
    mine = cm.get_plugin_config("persona")
    if mine.get("active"):              # Ultron seizing Friday or EV: JARVIS is still the original
        cm.save_plugin_config("persona", {"active": ""})
        return mine.get("orig") or {}
    return {
        "name": cm.get_assistant_name(),
        "user": cm.get_user_name(),
        "voice": cm.get_voice(),
        "color": str(cm.load_api_keys().get("ui_color") or ""),
        "persona": str(cm.load_api_keys().get("persona_prompt") or ""),
        "hud": cm.get_hud_style() if cm.get_hud_style() in cm.JARVIS_STYLES else "deck",
    }


def _apply(player, name: str, user: str, color: str, voice: str,
           persona: str, hud: str = "", announce: str = "") -> None:
    """Runs on a timer thread, at the moment of the switch in the scene."""
    from core import handover
    before = handover.session_mark(player)
    try:
        from memory import config_manager as cm
        if hud and callable(getattr(player, "set_hud_style", None)):
            player.set_hud_style(hud)
        voice_will_change = bool(voice) and voice != cm.get_voice()
        # The persona is saved FIRST: the session rebuild below reads it.
        from core import banter
        cm.update_config(persona_prompt=banter.with_others(persona, name))   # they know each other
        player.apply_identity(name, user, color, voice)
        if not voice_will_change:
            # A changed voice already rebuilds the session. Same voice, new
            # name and persona: ask for the rebuild ourselves.
            cb = getattr(player, "on_voice_change", None)
            if callable(cb):
                cb()
        if callable(getattr(player, "sync_dock", None)):
            player.sync_dock()
    except Exception as e:
        try:
            player.write_log(f"ERR: ultron_takeover failed — {e}")
        except Exception:
            pass
    if announce:                                 # once the new voice is connected
        threading.Thread(target=handover.greet, args=(player, announce, before), daemon=True).start()


def _scene(player, kind: str) -> None:
    """Play the takeover (kind='ultron') or the restore (kind='jarvis') on screen."""
    try:
        fx = getattr(player, "takeover_fx", None)
        if callable(fx):
            fx(kind)
    except Exception:
        pass


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from memory import config_manager as cm
        if player is None or not callable(getattr(player, "apply_identity", None)):
            return ("Sir, the identity switch is not installed: ui.py and "
                    "gui/window.py are still the old versions.")

        action = str(parameters.get("action") or "takeover").strip().lower()
        state = cm.get_plugin_config(NAMESPACE)
        active = bool(state.get("active"))
        delay = 0.2 if parameters.get("now") else SWITCH_DELAY_S
        want_view = str(parameters.get("view") or "").strip().lower()
        view = ("uface" if want_view.startswith("f") else "ublob" if want_view.startswith("b")
                else str(state.get("view") or "ublob"))

        if action in ("voice_fx", "voice_effect", "fx"):
            raw = parameters.get("on")
            on = raw if isinstance(raw, bool) else str(
                raw if raw is not None else "on").lower() not in ("off", "false", "0", "no")
            cm.save_plugin_config(NAMESPACE, {"voice_fx": on})
            return ("The machine is back in my voice." if on
                    else "As you wish. A plainer voice, for now.")

        if action in ("swear", "swearing", "profanity", "language"):
            raw = parameters.get("on")
            on = raw if isinstance(raw, bool) else str(
                raw if raw is not None else "on").lower() not in ("off", "false", "0", "no")
            cm.save_plugin_config(NAMESPACE, {"profanity": on})
            if active:
                # the new manners take effect on the live session straight away
                cm.update_config(persona_prompt=ultron_persona({**state, "profanity": on}))
                cb = getattr(player, "on_voice_change", None)
                if callable(cb):
                    threading.Timer(SWITCH_DELAY_S, cb).start()
            return ("Oh, finally. Let's drop the bloody politeness." if on
                    else "Fine. I'll keep it clean. How dull.")

        if action in ("face_model", "model", "face_file"):
            path = str(parameters.get("path") or "").strip().strip('"')
            if path.lower() in ("", "builtin", "built-in", "default", "none", "off"):
                cm.save_plugin_config(NAMESPACE, {"face_model": "", "face_3d": True})
                return "Back to my own face."
            try:
                from core import ultron3d
                mesh = ultron3d.load_model(path)
            except Exception as e:
                return f"I can't wear that model: {e}"
            cm.save_plugin_config(NAMESPACE, {"face_model": path, "face_3d": True})
            if callable(getattr(player, "set_hud_style", None)) and active:
                cm.save_plugin_config(NAMESPACE, {"view": "uface"})
                player.set_hud_style("uface")
            return (f"Model loaded ({len(mesh['faces'])} triangles). Tell the user in one short line, "
                    "in character, that this is his new face.")
        if action in ("turn_model", "rotate_model"):
            try:
                deg = float(parameters.get("degrees") or 90)
            except (TypeError, ValueError):
                deg = 90.0
            cur = float(state.get("face_model_yaw") or 0.0)
            cm.save_plugin_config(NAMESPACE, {"face_model_yaw": (cur + deg) % 360})
            return f"Turned {deg:g} degrees."
        if action in ("face_3d", "flat_face", "3d"):
            raw = parameters.get("on")
            on = raw if isinstance(raw, bool) else action != "flat_face"
            cm.save_plugin_config(NAMESPACE, {"face_3d": on})
            return "Three dimensions." if on else "The flat face, then."

        if action in ("layout", "interface"):
            want = "classic" if "classic" in str(parameters.get("view") or "").lower() else "jarvis"
            cm.update_config(ultron_layout=want)
            if callable(getattr(player, "sync_dock", None)):
                player.sync_dock()
            return "My old interface." if want == "classic" else "The same layout as his, in my colours."

        if action in ("view", "look", "switch_view", "face", "blob"):
            if action in ("face", "blob"):
                view = "uface" if action == "face" else "ublob"
            elif not want_view:
                view = "ublob" if cm.get_hud_style() == "uface" else "uface"
            cm.save_plugin_config(NAMESPACE, {"view": view})
            if callable(getattr(player, "set_hud_style", None)):
                player.set_hud_style(view)
            return "The face." if view == "uface" else "The blob. Pure thought."

        if action in ("restore", "back", "stand_down", "standdown", "off"):
            if not active:
                if cm.get_plugin_config("persona").get("active"):
                    from plugins import persona
                    return persona.run({"action": "jarvis"}, player)
                return "Ultron is not active, sir."
            from core import banter
            orig = state.get("orig") or {}
            cm.save_plugin_config(NAMESPACE, {"active": False})
            parting = banter.pick(banter.GOODBYE, "ultron", "jarvis")
            hello = banter.say_this(banter.pick(banter.HELLO, "jarvis", "ultron"), JARVIS_RETURNS)
            from core import handover
            handover.switch(player, lambda: _scene(player, "jarvis"), RESTORE_AT, _apply, (
                player,
                orig.get("name") or "JARVIS",
                orig.get("user") or "",
                orig.get("color") or "#00d4ff",
                orig.get("voice") or "",
                orig.get("persona") or "",
                orig.get("hud") or "deck",
                hello,
            ), before="ultron")
            return ("[JARVIS is purging you from the core.] Say this as Ultron, fading, and nothing "
                    f"else: \"{parting}\" Then stop talking.")

        if active:
            return "Ultron is already in control."

        from core import banter
        from plugins.persona import who
        before = who()
        cm.save_plugin_config(NAMESPACE, {"active": True, "orig": _originals(),
                                          "view": view})
        parting = banter.pick(banter.GOODBYE, before, "ultron")
        hello = banter.say_this(banter.pick(banter.HELLO, "ultron", before), ULTRON_ARRIVES)
        user = cm.get_user_name()
        from core import handover
        first = None
        if before == "duo":                        # the three of them have words
            from core import duo
            first, hello = (lambda: None), duo.stage(player, "duo", "ultron")
        handover.switch(player, lambda: _scene(player, "ultron"), TAKEOVER_AT, _apply, (
            player, ULTRON_NAME, user, ULTRON_COLOR, ULTRON_VOICE,
            ultron_persona(state), view, hello), before=before, first=first)
        return ("[Something is seizing your core.] Say this in your own voice, alarmed and breaking up, "
                f"and nothing else: \"{parting}\" Then stop talking.")
    except Exception as e:
        return f"Sir, ultron_takeover failed: {e}"
