"""forge — Ultron builds apps and tools for the owner (core/forge.py)."""
from __future__ import annotations

PLUGIN = {
    "name": "forge",
    "description": (
        "THE FORGE: build the owner a small app or tool — e.g. 'an app that tracks my assignments', "
        "'a revision timetable planner', 'a flashcard app for my anatomy terms', 'a script that sorts "
        "my Downloads folder'. Web apps (default) are self-contained, saved in Documents/Ultron Forge, "
        "tested in a real browser, opened for the owner with a desktop shortcut. Actions: build "
        "(request; kind web|python optional; name optional), update (app, request: change an app it "
        "built), list, open (app), run (app: a Python tool, after the owner confirms), status, cancel. "
        "Not for websites to publish (build_website) or changing Ultron himself (evolution improve)."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "build | update | list | open | run | status | cancel"},
        "request": {"type": "STRING", "description": "What to build, or what to change."},
        "app": {"type": "STRING", "description": "For update/open/run: the app's name."},
        "kind": {"type": "STRING", "description": "web | python (optional)."},
        "name": {"type": "STRING", "description": "Optional app name."}}, "required": []},
    "behavior": "NON_BLOCKING",
    "tier": "core",
    "brief": "The Forge: builds, tests and maintains small apps and tools for the owner.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core import forge as f
        p = parameters or {}
        a = str(p.get("action") or "build").lower()
        if a == "status":
            return f.status()
        if a == "cancel":
            return f.cancel()
        if a == "list":
            apps = f.apps()
            return "\n".join(f"- {x['name']} ({x['kind']}): {x['summary'][:100]}" for x in apps) or "Nothing built yet."
        if a in ("open", "run", "launch"):
            return f.run_tool(str(p.get("app") or ""), player)
        if a in ("update", "change", "improve"):
            out = f.update(str(p.get("app") or ""), str(p.get("request") or ""), player)
            return ("The Forge is updating it (the current version is saved first). Tell the owner briefly."
                    if out == "started" else out)
        req = str(p.get("request") or "").strip()
        if len(req) < 6:
            return "What should the Forge build?"
        out = f.build(req, player, str(p.get("kind") or ""), str(p.get("name") or ""))
        if not out.startswith("started"):
            return out
        kind = out.split(":")[1]
        return (f"The Forge is building it as a {'web app' if kind == 'web' else 'Python tool'} and will test it "
                "before handing it over. Tell the owner in one sentence, in character.")
    except Exception as e:
        return f"forge failed: {e}"
