"""core/evolution — Ultron keeping himself up to date and improving himself.

    updater.py   fetch and install official updates, keep backups, roll back
    engineer.py  THE ENGINEER: improve his own code in an isolated lab copy
    phoenix.py   (core/phoenix.py) restart what crashed, within limits

The launcher (launcher.py, in the install folder) is what makes updates and
rollbacks safe: it is a separate process, so a broken update cannot stop the
thing that repairs it.
"""

import os as _os

exit_code = [0]


def under_launcher() -> bool:
    return _os.environ.get("ULTRON_LAUNCHER") == "1"


def request_restart(player=None) -> bool:
    """Close the app so the launcher starts it again (exit code 75). Without
    the launcher, nothing happens and the caller should ask for a manual restart."""
    if not under_launcher():
        return False
    exit_code[0] = 75
    try:
        from PyQt6.QtCore import QMetaObject, Qt
        from PyQt6.QtWidgets import QApplication
        app = QApplication.instance()
        if app is not None:
            QMetaObject.invokeMethod(app, "quit", Qt.ConnectionType.QueuedConnection)
            return True
    except Exception:
        pass
    return False


def startup_notice() -> str:
    """Anything the launcher wants said (an update installed, a rollback, a
    recovered crash), consumed once."""
    try:
        from core.evolution import updater
        st = updater.state()
        note = st.pop("notice", "")
        offer = st.get("offer")
        updater._write_state(st)
        if offer and not note:
            note = (f"An update is available: {offer.get('message', '')}. Ask the owner if they want it "
                    "installed (evolution action='install').")
        return note
    except Exception:
        return ""
