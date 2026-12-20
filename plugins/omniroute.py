"""
omniroute — connect JARVIS / Ultron to an OmniRoute gateway and pick combos by voice.

    "Connect to OmniRoute"                       -> action=connect
    "Use the combo coding-pro for coding"        -> action=set_combo, combo=coding-pro, job=coding
    "Which OmniRoute combos do I have?"          -> action=list
    "Is OmniRoute working?"                      -> action=status
    "Stop using OmniRoute"                       -> action=disconnect

The ⧉ OMNI button on the dock opens the same settings with a form.
All the work is in core/omniroute.py.
"""
from __future__ import annotations

PLUGIN = {
    "name": "omniroute",
    "description": (
        "Connects the assistant's brain to the OmniRoute AI gateway "
        "(localhost:20128) and chooses which OmniRoute COMBO (named model pool "
        "with fallback) each kind of work uses. action='connect' for 'connect "
        "to OmniRoute'; 'set_combo' for 'use combo X' / 'use combo X for "
        "coding'; 'list' for 'what combos do I have'; action='status' WHENEVER "
        "the user asks 'are you connected to OmniRoute', 'is OmniRoute on', 'are "
        "you using OmniRoute', 'which combo are you using' or 'is OmniRoute "
        "working' — never answer that from memory, this runs a real test; "
        "'disconnect' for 'stop using OmniRoute'; "
        "'open' to show the OmniRoute settings window."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING",
                       "description": "connect | set_combo | list | status | test | disconnect | open"},
            "combo": {"type": "STRING",
                      "description": "Combo or model name, e.g. 'auto', 'auto/coding', 'my-pool'."},
            "job": {"type": "STRING",
                    "description": "main (default) | fast | smart | coding | vision"},
            "url": {"type": "STRING", "description": "Gateway address if not the default."},
        },
        "required": [],
    },
    "tier": "core",
    "brief": 'OmniRoute gateway: connect, check connection, choose combos.'
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core import omniroute as om
        p = parameters or {}
        action = str(p.get("action") or "status").strip().lower()
        combo = str(p.get("combo") or "").strip()
        job = str(p.get("job") or "main").strip().lower()
        if job not in om.TIERS:
            job = "main"

        if action == "open":
            if player is not None and callable(getattr(player, "open_omniroute", None)):
                player.open_omniroute()
                return "The OmniRoute settings are on screen."
            return "The OmniRoute window is not available in this build."

        if action == "connect":
            url = str(p.get("url") or "").strip() or om.settings()["url"]
            models, err = om.list_models(url=url, refresh=True)
            if err:
                return err
            om.save(url=url, main=combo or om.settings()["main"] or "auto",
                    first=True, coding_on=True)
            ok, msg = om.test()
            n = sum(1 for m in models if m["combo"])
            return (f"Connected to OmniRoute. {n} combos available. Test: {msg}" if ok
                    else f"Saved OmniRoute, but the test call failed: {msg}")

        if action == "set_combo":
            if not combo:
                return "Which combo should I use?"
            if job == "main":
                om.save(main=combo)
            else:
                om.save(combos={job: combo})
            return f"OmniRoute will use the combo {combo} for {job if job != 'main' else 'everything'}."

        if action == "list":
            names = om.combos()
            if not names:
                _, err = om.list_models(refresh=True)
                return err or "OmniRoute reports no combos."
            if player is not None:
                try:
                    player.show_content("OmniRoute combos", "\n".join(names[:60]))
                except Exception:
                    pass
            return f"{len(names)} combos: " + ", ".join(names[:8]) + ("…" if len(names) > 8 else "")

        if action == "disconnect":
            r = om.disconnect()
            return "OmniRoute is no longer used." if r == "ok" else r

        # status / test
        s = om.settings()
        if not s["connected"]:
            _, err = om.list_models(refresh=True)
            running = "" if err else " The gateway is running, though."
            return ("No — I am not connected to OmniRoute; my thinking runs on Gemini." + running
                    + " Press OMNI or say 'connect to OmniRoute' to connect.")
        ok, msg = om.test()
        per = ", ".join(f"{t}={s[t]}" for t in ("fast", "smart", "coding", "vision") if s[t])
        return (("Yes — I am connected to OmniRoute and it answered: " if ok
                 else "I am set to use OmniRoute, but it is NOT answering right now: ")
                + f"{msg}. Main combo {s['main']}"
                + (f"; {per}" if per else "") + ".")
    except Exception as e:
        return f"OmniRoute failed: {e}"
