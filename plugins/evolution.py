"""
evolution — updates, self-improvement, recovery and self-knowledge.
Engines: core/evolution/updater.py, core/evolution/engineer.py, core/phoenix.py, launcher.py.
"""
from __future__ import annotations

import importlib.util
import platform
import time
from pathlib import Path

PLUGIN = {
    "name": "evolution",
    "description": (
        "Ultron's own upkeep. UPDATES: 'status', 'check' (is there an update?), 'install' (opens a download "
        "screen with time and storage; no restart unless the owner chooses it), 'channel' (value auto|ask|off), 'history', 'rollback' (undo the last update "
        "or improvement). THE ENGINEER — improving his own code in an isolated lab, tested, installed "
        "only after the owner confirms: 'improve' (goal: what to get better at or fix), "
        "'engineer_status', 'cancel', 'proposals', 'apply' (proposal id — shows a CONFIRM button), "
        "'discard' (proposal id), 'mode' (value ask|autopilot|full: how independently changes install), "
        "'preference' (value: a standing wish for how he should look/behave, used in every change). LIVE "
        "INTEGRATION: 'integrate' (value: path to a .zip/.7z/.rar or folder of new feature files, e.g. one "
        "Claude made) — unpacks, places, scans, tests in a lab, then installs with backup. SELF-KNOWLEDGE: 'limitations' (what works, what's missing or broken, "
        "and why — use for 'what can't you do?', 'what's wrong with you?', 'run a diagnostic')."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING"},
        "goal": {"type": "STRING", "description": "For improve."},
        "proposal": {"type": "STRING", "description": "For apply/discard."},
        "value": {"type": "STRING", "description": "For channel: auto|ask|off. For mode: ask|autopilot|full. For preference: the wish. For integrate: the file or folder path."}},
        "required": []},
    "behavior": "NON_BLOCKING",
    "tier": "core",
    "brief": "Self-updates with rollback, The Engineer (self-improvement, owner-approved), diagnostics.",
}

_DEPS = [
    ("playwright", "browser automation (browser_control)"),
    ("sherpa_onnx", "Voice ID"),
    ("pdfplumber", "reading lecture PDFs"),
    ("pptx", "reading PowerPoint lectures"),
    ("docx", "reading Word documents"),
    ("psutil", "system monitoring, Sentinel, Phoenix"),
    ("sounddevice", "microphone and speakers"),
    ("PyQt6.QtWebEngineWidgets", "Roamies"),
    ("uiautomation", "Pilot and Navigator (Windows UI Automation)"),
    ("mediapipe", "hand and face tracking"),
]


def _have(mod: str) -> bool:
    try:
        return importlib.util.find_spec(mod) is not None
    except Exception:
        return False


def limitations() -> str:
    from core.evolution import updater, engineer
    from core import evolution
    lines = []
    st = updater.state()
    lines.append(f"Version: {st.get('sha', 'unknown (installed from a zip)')[:7] or 'unknown'}; updates: "
                 f"{updater.channel()}; launcher protection: {'on' if evolution.under_launcher() else 'OFF (started with main.py, so no auto-rollback)'}.")
    winos = platform.system() == "Windows"
    lines.append(f"Platform: {platform.system()} {platform.release()}." +
                 ("" if winos else " Navigator, Pilot, Sentinel and Focus need Windows and are off here."))
    missing = [f"{what} (needs {mod})" for mod, what in _DEPS if not _have(mod)]
    lines.append("Missing packages, so these don't work: " + "; ".join(missing) if missing
                 else "All optional packages are installed.")
    try:
        from memory.config_manager import load_api_keys
        cfg = load_api_keys()
        brains = []
        if cfg.get("gemini_api_key"):
            brains.append("Gemini")
        if (cfg.get("plugin_config") or {}).get("omniroute", {}).get("base_url") or cfg.get("omniroute_url"):
            brains.append("OmniRoute")
        if cfg.get("local_only"):
            brains.append("a local model only")
        lines.append("Models: " + (", ".join(brains) or "none configured — I can't think without one"))
    except Exception:
        pass
    plugins = sorted(p.stem for p in (updater.ROOT / "plugins").glob("*.py") if not p.stem.startswith("_"))
    lines.append(f"Plugins: {len(plugins)}.")
    try:
        from core import phoenix
        lines.append(phoenix.status())
    except Exception:
        pass
    props = [p for p in engineer.proposals() if p.get("status") == "proposed"]
    if props:
        lines.append("Improvements waiting for approval: " + "; ".join(f"{p['id']}: {p['title']}" for p in props))
    lines.append("Known hard limits: I can't read scanned PDFs without text; I can't see inside games in "
                 "exclusive fullscreen; Navigator won't send messages, buy things, change system settings "
                 "or type passwords; The Engineer can't change my safety, update or recovery code.")
    return "\n".join(lines)


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core.evolution import updater, engineer
        from core import evolution
        p = parameters or {}
        a = str(p.get("action") or "status").strip().lower()
        if a in ("limitations", "diagnostic", "diagnostics", "self_report", "health"):
            return "[SELF-REPORT — facts from real checks; summarise honestly, limitations first]\n" + limitations()
        if a == "check":
            r = updater.check()
            if r.get("error"):
                return r["error"]
            if r.get("available"):
                return (f"An update is available: {r.get('message', '')} ({r['latest'][:7]}, {r.get('date', '')[:10]}). "
                        "Ask the owner whether to install it now (action='install').")
            return "I'm up to date." + (f" ({r['note']})" if r.get("note") else "")
        if a in ("install", "update", "update_now"):
            if not evolution.under_launcher():
                return ("Updates install when I start through launcher.py (which can also undo a bad one). "
                        "Tell the owner to close me and start me with: python launcher.py")
            if player is not None and hasattr(player, "show_update"):
                player.show_update()
                return ("The update screen is open: it shows the download, the time left and the storage. "
                        "You keep running; it installs at the next start, or when the owner presses "
                        "Restart now. Say so in one short sentence.")
            updater.EVO.mkdir(parents=True, exist_ok=True)
            (updater.EVO / "install_now").write_text("1")
            evolution.request_restart(player)
            return "Restarting to install the update. Tell the owner in one short sentence."
        if a == "channel":
            v = str(p.get("value") or "").lower()
            if v not in ("auto", "ask", "off"):
                return f"Updates are set to '{updater.channel()}'. Options: auto, ask, off."
            from memory.config_manager import update_config
            update_config(update_channel=v)
            return {"auto": "I'll install verified updates by myself and undo any that break.",
                    "ask": "I'll download updates and ask before installing.",
                    "off": "Automatic updates are off."}[v]
        if a == "history":
            h = updater.state().get("history", [])[-10:]
            if not h:
                return "No updates or changes installed through the updater yet."
            return "\n".join(f"{time.strftime('%d %b %H:%M', time.localtime(x['time']))} {x['kind']}: {x['label']}"
                             for x in h)
        if a in ("rollback", "undo"):
            r = updater.rollback("the owner asked")
            if r.get("error"):
                return r["error"].capitalize() + "."
            restarted = evolution.request_restart(player)
            return (f"Undid the {r['kind']} '{r['rolled_back']}'. "
                    + ("Restarting to load the previous version." if restarted else "Restart me to finish."))
        if a in ("improve", "engineer", "upgrade_yourself", "evolve"):
            goal = str(p.get("goal") or "").strip()
            if len(goal) < 6:
                return "What should The Engineer improve?"
            out = engineer.start(goal, player)
            if out != "started":
                return out
            return ("The Engineer has started in an isolated copy of my code. It will test everything and "
                    "come back with a proposal for the owner to approve; nothing changes until then. Tell "
                    "the owner in one sentence, in character.")
        if a in ("engineer_status", "progress"):
            return engineer.status()
        if a == "cancel":
            return engineer.cancel()
        if a == "proposals":
            ps = engineer.proposals()[-8:]
            if not ps:
                return "No proposals yet."
            return "\n".join(f"{x['id']}: {x['title']} — {x['status']}, risk {x['risk']}, {len(x['files'])} files"
                             for x in ps)
        if a == "apply":
            return engineer.apply(str(p.get("proposal") or ""), player)
        if a in ("mode", "evolution_mode"):
            v = str(p.get("value") or "").lower()
            if v not in engineer.MODES:
                return f"Evolution mode is '{engineer.mode()}'. Options: ask, autopilot, full."
            from memory.config_manager import update_config
            update_config(evolution_mode=v)
            return {"ask": "I'll propose every change and wait for your CONFIRM.",
                    "autopilot": "Changes you ask for will install themselves once every check passes (not high-risk ones).",
                    "full": "Autopilot, and I'll also start fixing components that keep failing. Protected systems stay off-limits."}[v]
        if a in ("preference", "preferences", "prefer"):
            prefs = engineer.preferences()
            v = str(p.get("value") or p.get("goal") or "").strip()
            if v.lower().startswith(("forget", "remove", "clear")):
                engineer.set_preferences([] if "all" in v.lower() or v.lower() == "clear" else
                                         [x for x in prefs if v.split(None, 1)[-1].lower() not in x.lower()])
                return "Done."
            if v:
                engineer.set_preferences(prefs + [v])
                return f"I'll keep that in mind for every change I make to myself: {v}"
            return "My standing preferences: " + ("; ".join(prefs) or "none yet")
        if a in ("integrate", "install_package", "add_files"):
            from core.evolution import integrate
            path = str(p.get("value") or p.get("goal") or "").strip()
            if not path:
                return "Which file or folder? Give me its full path (e.g. from Downloads)."
            rep = integrate.inspect(path)
            if not rep.get("ok"):
                return rep.get("error", "Couldn't read it.")
            text = integrate.describe(rep)
            if rep.get("status") != "ready":
                return text
            if engineer.mode() in ("autopilot", "full") and not rep["flags"] and not rep["new_packages"]:
                return text + "\n" + integrate.install(rep["id"], player)
            from core import confirm
            return text + "\n" + confirm.request(
                "integrate", f"Integrate {rep['source'].split('/')[-1].split(chr(92))[-1]}",
                f"{len(rep['new'])} new, {len(rep['changed'])} changed files · all checks passed",
                run=lambda: integrate.install(rep["id"], player))
        if a == "discard":
            import json
            f = engineer.PROPOSALS / str(p.get("proposal") or "") / "proposal.json"
            if not f.exists():
                return "There's no proposal with that id."
            d = json.loads(f.read_text(encoding="utf-8"))
            d["status"] = "discarded"
            f.write_text(json.dumps(d, indent=1), encoding="utf-8")
            return "Discarded."
        st = updater.state()
        last = st.get("last_check")
        return (f"Version {st.get('sha', '')[:7] or 'unknown'}; updates: {updater.channel()}; last checked "
                + (time.strftime('%d %b %H:%M', time.localtime(last)) if last else "never")
                + ("; an update is waiting" if st.get("offer") else "") + f". {engineer.status()}")
    except Exception as e:
        return f"evolution failed: {e}"
