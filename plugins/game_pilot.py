"""game_pilot — Ultron learns, watches, coaches and plays games (core/game_pilot.py)."""
from __future__ import annotations

PLUGIN = {
    "name": "game_pilot",
    "description": (
        "GAME PILOT — ALWAYS use this (never autopilot) to play any video game. 'play' (goal, game optional = the one on screen, minutes): Ultron moves the character and plays toward the goal "
        "with the keyboard and mouse ('start a survival world and build a house before night'); it confirms "
        "on screen first. 'watch' (on true/false): watches the game and coaches out loud. 'assist' (question): "
        "answers about the game on screen right now ('what should I do?', 'how do I beat this?'). 'move' (keys such as ['w'] or ['w','space'], "
        "seconds, turn -100..100): use this for 'walk forward', 'jump', 'go left', 'turn around'. 'cancel': cancel "
        "game research. 'research' "
        "(game): studies a game's controls, mechanics and strategy. 'profile' (game): what it knows and has "
        "learned. 'stop'. Competitive online games with anti-cheat are watch/assist only. Best for turn-based, "
        "strategy, survival/building, farming, puzzle and RPG exploring; not fast reflex games."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "play | move | watch | assist | research | cancel | profile | stop | status"},
        "goal": {"type": "STRING"}, "game": {"type": "STRING"}, "question": {"type": "STRING"},
        "minutes": {"type": "INTEGER", "description": "For play: session length (default 30, max 120)."},
        "on": {"type": "BOOLEAN"},
        "keys": {"type": "ARRAY", "items": {"type": "STRING"}, "description": "For move."},
        "seconds": {"type": "NUMBER", "description": "For move (up to 5)."},
        "turn": {"type": "NUMBER", "description": "For move: turn the camera, -100 left to 100 right."}}, "required": []},
    "behavior": "NON_BLOCKING",
    "tier": "core",
    "brief": "Game Pilot: research a game, watch and coach, or play it toward a goal; learns per game.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core import game_pilot as gp
        p = parameters or {}
        a = str(p.get("action") or "status").lower()
        game = str(p.get("game") or "").strip()
        if a == "play":
            goal = str(p.get("goal") or "").strip()
            if len(goal) < 4:
                return "What should I do in the game?"
            return gp.play(goal, game, int(p.get("minutes") or 30), player)
        if a == "watch":
            on = p.get("on")
            return gp.watch(on is not False, game, player=player)
        if a == "move":
            from core import game_loop
            keys = p.get("keys") or []
            keys = keys if isinstance(keys, list) else str(keys).replace("+", " ").split()
            return game_loop.move(keys, float(p.get("seconds") or 1), float(p.get("turn") or 0), player)
        if a == "cancel":
            return f"Cancelled {gp.cancel_research()} game research task(s)."
        if a == "stop":
            gp.watch(False)
            from core import game_loop
            game_loop.stop()
            return "Stopped."
        if a == "research":
            name = game or gp.detect()["name"]
            gp.research(name, player)
            return f"Researching {name} in the background (controls, mechanics, strategy). I'll say when it's done."
        if a == "assist":
            name = game or gp.detect()["name"]
            d = gp.watch_once(name)
            q = str(p.get("question") or "what should I do next?")
            return (f"[GAME PILOT — {name}] On screen now: {d.get('state', 'unclear')}. What I know about this game:\n"
                    f"{gp.knowledge_brief(name, 25) or '(nothing yet — offer to research it)'}\n"
                    f"Answer the owner's question ('{q}') from this, briefly and concretely; say when something is a "
                    "guess. If it's a competitive game, coaching is fine but don't offer to play it.")
        if a == "profile":
            name = game or gp.detect()["name"]
            prof = gp.profile(name)
            return (f"{prof['name']}: {len(prof['facts'])} facts, {len(prof['lessons'])} lessons from "
                    f"{prof.get('sessions', 0)} sessions" + (", researched" if prof.get("researched") else ", not researched yet")
                    + ".\n" + gp.knowledge_brief(name, 20))
        s = gp.status()
        if s["playing"]:
            return f"Playing {s['game'] or 'your game'} ({s['status']}): {s['goal']} — turn {s['step']}. Now: {s['last']}"
        if s["watching"]:
            return f"Watching {s['watch_game']}: {s['watch_state']}"
        return "Game Pilot is idle. Known games: " + (", ".join(f"{x['name']} ({x['sessions']} sessions)" for x in s["profiles"]) or "none yet")
    except Exception as e:
        return f"game_pilot failed: {e}"
