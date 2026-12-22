"""hive — the phone side: connection info, notifications, files to the phone, start with Windows."""
from __future__ import annotations

import shutil
from pathlib import Path

PLUGIN = {
    "name": "hive",
    "description": (
        "ULTRON HIVE, the owner's iPhone app. 'info' (how to open it on the phone, at home and away), "
        "'mini' (how to get the small chat page with notifications on the phone), "
        "'notifications' (set up push notifications), 'send_file' (path: put a PC file in the phone's "
        "Files tab, e.g. 'send this PDF to my phone'), 'notify' (text: push a message to the phone now), "
        "'startup_on' / 'startup_off' (start Ultron with Windows)."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "info | mini | notifications | send_file | notify | startup_on | startup_off"},
        "path": {"type": "STRING"}, "text": {"type": "STRING"}}, "required": []},
    "tier": "core",
    "brief": "Hive: the iPhone app — info, push notifications, send files to the phone, start with Windows.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        p = parameters or {}
        a = str(p.get("action") or "info").lower()
        from dashboard import hive
        from core import hive_notify
        if a == "startup_on":
            from core import winstart
            return winstart.enable()
        if a == "startup_off":
            from core import winstart
            return winstart.disable()
        if a == "notifications":
            info = hive_notify.setup()
            hive_notify.send("Ultron is connected", "Notifications from your PC will arrive here.", "low")
            return (f"Push notifications ready. On the iPhone: install the free 'ntfy' app, tap +, and subscribe "
                    f"to the topic {info['topic']} (server {info['server']}). Keep the topic private.")
        if a == "notify":
            return "Sent." if hive_notify.send("Ultron", str(p.get("text") or "")[:300]) else \
                "Phone notifications aren't set up yet (hive action='notifications')."
        if a == "send_file":
            src = Path(str(p.get("path") or "").strip().strip('"')).expanduser()
            if not src.is_file():
                return f"I can't find {src}."
            dst = hive.outbox() / src.name
            shutil.copy2(src, dst)
            hive_notify.send("File ready on your PC", f"{src.name} is in the Files tab of the Hive app.", "default")
            return f"{src.name} is ready in the phone's Files tab (Documents\\Ultron Outbox)."
        ts = hive.tailscale_ip()
        if a == "mini":
            from dashboard.server import _local_ip
            return (f"On the phone open http://{ts or _local_ip()}:8000/hive/mini, pair it, then Share → Add to Home Screen.")
        try:
            from dashboard.server import _local_ip
            lan = _local_ip()
        except Exception:
            lan = "<this PC's address>"
        return (f"On the iPhone, open Safari at http://{lan}:8000/hive, tap Share → Add to Home Screen, open it, "
                "and pair with the key from Remote Control. "
                + (f"Away from home it works at http://{ts}:8000/hive through Tailscale." if ts else
                   "To use it away from home, install Tailscale (free) on this PC and the iPhone and sign in to "
                   "the same account on both; then it works anywhere, encrypted, with nothing opened to the internet."))
    except Exception as e:
        return f"hive failed: {e}"
