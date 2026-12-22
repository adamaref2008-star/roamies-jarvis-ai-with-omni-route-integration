"""Phone notifications the user sets up by voice."""

PLUGIN = {
    "name": "phone_alerts",
    "description": (
        "Set up notifications sent to the user's PHONE: 'notify my phone at 6 to study' (kind=once, "
        "value=18:00), 'every day at 9' (daily), 'every 30 minutes' (every, value=30), 'when my "
        "battery is under 20' (battery, value=20), 'tell my phone when Blender closes / the "
        "download finishes' (app_closed, value=program name). action=add | list | delete | test."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "add | list | delete | test"},
            "kind": {"type": "STRING", "description": "once | daily | every | battery | app_closed"},
            "value": {"type": "STRING", "description": "Time (24h), minutes, percent or program name."},
            "text": {"type": "STRING", "description": "What the notification should say; for delete, its id or text."},
        },
        "required": ["action"],
    },
    "tier": "core",
    "brief": "Notifications to the user's phone: at a time, repeating, low battery, program closed.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    from core import alerts, hive_notify
    p = parameters or {}
    action = str(p.get("action") or "list").lower()
    setup = ("" if hive_notify.enabled() else
             " Phone notifications aren't connected yet: open the mini page on the phone and tap Set up.")
    if action == "add":
        try:
            row = alerts.add(p.get("kind"), p.get("value"), p.get("text"))
        except ValueError as e:
            return str(e)
        return f"Set: {alerts.describe(row)}.{setup}"
    if action == "delete":
        return "Removed." if alerts.delete(str(p.get("text") or p.get("value") or "")) else "I couldn't find that one."
    if action == "test":
        return "Sent." if hive_notify.send("Ultron", "Test notification.") else setup.strip()
    rows = alerts.everything()
    return ("\n".join(f"{r['id']}  {alerts.describe(r)}" for r in rows) or "No notifications set up.") + setup
