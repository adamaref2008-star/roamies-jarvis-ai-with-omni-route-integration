"""
core/forge_check.py — load a Forge app in a real browser engine and report what broke.

Run as its own process (Qt wants its own main thread):

    python -m core.forge_check <path/to/index.html> [seconds]

Prints one JSON line: {"ok", "title", "text_chars", "errors": [...], "warnings": [...]}.
Every JavaScript error and uncaught exception the page raises while loading and
running for a couple of seconds is caught here, the way a developer would see it
in the browser console.
"""
from __future__ import annotations

import json
import os
import sys


def main() -> int:
    path = os.path.abspath(sys.argv[1])
    secs = float(sys.argv[2]) if len(sys.argv) > 2 else 2.5
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--no-sandbox --disable-gpu")
    from PyQt6.QtCore import QTimer, QUrl
    from PyQt6.QtWebEngineCore import QWebEnginePage
    from PyQt6.QtWidgets import QApplication

    out = {"ok": False, "title": "", "text_chars": 0, "errors": [], "warnings": []}

    class Page(QWebEnginePage):
        def javaScriptConsoleMessage(self, level, message, line, source):
            item = f"{message} (line {line})"
            if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
                out["errors"].append(item[:300])
            elif level == QWebEnginePage.JavaScriptConsoleMessageLevel.WarningMessageLevel:
                out["warnings"].append(item[:300])

    app = QApplication(sys.argv[:1])
    page = Page()
    loaded = {"ok": None}
    page.loadFinished.connect(lambda ok: loaded.update(ok=ok))
    page.load(QUrl.fromLocalFile(path))

    def finish():
        def got(res):
            if isinstance(res, dict):
                out["title"] = str(res.get("title") or "")
                out["text_chars"] = int(res.get("chars") or 0)
            out["ok"] = bool(loaded["ok"]) and not out["errors"]
            if loaded["ok"] is False:
                out["errors"].insert(0, "the page failed to load")
            print(json.dumps(out), flush=True)
            app.quit()
        page.runJavaScript("({title: document.title, chars: (document.body ? document.body.innerText.length : 0)})", got)

    QTimer.singleShot(int(secs * 1000), finish)
    QTimer.singleShot(int(secs * 1000) + 8000, lambda: (print(json.dumps(out), flush=True), app.quit()))
    app.exec()
    return 0


if __name__ == "__main__":
    sys.exit(main())
