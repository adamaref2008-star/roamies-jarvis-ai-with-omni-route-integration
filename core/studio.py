"""core/studio.py — the Studio: what JARVIS is writing, shown on the side.

Tools that write code (actions/code_helper.py, actions/dev_agent.py) report
what they are doing here, and the window draws it in the panel beside the HUD:
the files as tabs, the code as it is written, a live preview for web pages and
the run output.

This module knows nothing about Qt. It keeps one *session* — the current (or
last) piece of work — under a lock and hands a copy of it to
`player.show_studio(snapshot)`, which is thread-safe and draws on the Qt thread.
A player without that method (tests, the phone dashboard) simply gets nothing,
and every function here swallows its own errors: showing the work must never
be the reason the work fails.

A snapshot is a plain dict:

    {"id": int,                     # new for every begin()
     "title": str, "kind": "code" | "project",
     "status": "working" | "done" | "failed",
     "folder": str,                 # where the files live, "" if unknown
     "files": {path: {"code": str, "lang": str, "state": str,
                      "rev": int,   # +1 each time the content changes
                      "abs": str}}, # absolute path on disk, "" if unknown
     "order": [path, ...],          # in the order they first appeared
     "current": str,                # the file written most recently
     "steps": [[seconds, text], ...],
     "output": str,                 # what running it printed
     "summary": str}

File states: "waiting", "writing", "fixing", "done", "failed".
"""
from __future__ import annotations

import threading
import time
from pathlib import Path

_lock = threading.Lock()
_player = None
_S: dict = {}
_counter = 0

_MAX_CODE = 200_000        # a file longer than this is data, not something to watch
_MAX_STEPS = 60
_MAX_OUTPUT = 6000

_LANG_BY_EXT = {
    ".py": "python", ".js": "javascript", ".mjs": "javascript", ".jsx": "javascript",
    ".ts": "typescript", ".tsx": "typescript", ".html": "html", ".htm": "html",
    ".css": "css", ".json": "json", ".sh": "bash", ".ps1": "powershell",
    ".java": "java", ".c": "c", ".h": "c", ".cpp": "cpp", ".cs": "csharp",
    ".go": "go", ".rs": "rust", ".rb": "ruby", ".php": "php", ".sql": "sql",
    ".md": "markdown", ".yml": "yaml", ".yaml": "yaml", ".xml": "xml",
    ".svg": "xml", ".toml": "toml", ".txt": "text",
}


def language_for(path: str, hint: str = "") -> str:
    """The language a file is shown as: from its extension, else the hint."""
    ext = Path(str(path or "")).suffix.lower()
    return _LANG_BY_EXT.get(ext) or str(hint or "text").lower()


def _norm(path) -> str:
    """A path as the panel names it: forward slashes, no leading ./ or /."""
    p = str(path or "").replace("\\", "/")
    while p.startswith("./") or p.startswith("/"):
        p = p[2:] if p.startswith("./") else p[1:]
    return p or "untitled"


def _new_session(title: str, kind: str, folder: str) -> dict:
    global _counter
    _counter += 1
    return {"id": _counter, "title": str(title or "")[:120], "kind": kind,
            "status": "working", "folder": folder, "files": {}, "order": [],
            "current": "", "steps": [], "output": "", "summary": "",
            "started": time.time()}


def _publish() -> None:
    """Hand a copy of the session to the window. Called with `_lock` released."""
    show = getattr(_player, "show_studio", None)
    if show is None:
        return
    with _lock:
        if not _S:
            return
        snap = dict(_S)
        snap["files"] = {k: dict(v) for k, v in _S["files"].items()}
        snap["order"] = list(_S["order"])
        snap["steps"] = [list(s) for s in _S["steps"]]
    try:
        show(snap)
    except Exception:
        pass


def active() -> bool:
    """True while a session is open and still working."""
    with _lock:
        return bool(_S) and _S.get("status") == "working"


def begin(player, title: str, kind: str = "code", folder: str = "") -> None:
    """Open a new session. The panel clears and shows it at once."""
    global _player, _S
    try:
        with _lock:
            _player = player
            _S = _new_session(title, kind, str(folder or ""))
        _publish()
    except Exception:
        pass


def file(path: str, code: str, lang: str = "", state: str = "writing",
         abs_path: str | Path = "") -> None:
    """A file was written (or rewritten). `code` is its full content."""
    try:
        path = _norm(path)
        code = str(code or "")
        if len(code) > _MAX_CODE:
            code = code[:_MAX_CODE] + "\n… (shortened for the panel)"
        with _lock:
            if not _S:
                return
            f = _S["files"].get(path)
            if f is None:
                f = {"code": "", "lang": "", "state": "waiting", "rev": 0, "abs": ""}
                _S["files"][path] = f
                _S["order"].append(path)
            if code != f["code"]:
                f["code"] = code
                f["rev"] += 1
            f["lang"] = language_for(path, lang)
            f["state"] = state
            if abs_path:
                f["abs"] = str(abs_path)
            _S["current"] = path
        _publish()
    except Exception:
        pass


def plan(paths: dict[str, str]) -> None:
    """The files a project will have, before any is written: {path: what}."""
    try:
        with _lock:
            if not _S:
                return
            for p in paths:
                p = _norm(p) if p else ""
                if p and p not in _S["files"]:
                    _S["files"][p] = {"code": "", "lang": language_for(p), "state": "waiting",
                                      "rev": 0, "abs": ""}
                    _S["order"].append(p)
        _publish()
    except Exception:
        pass


def state(path: str, new_state: str) -> None:
    """A file changed state without its content changing."""
    try:
        path = _norm(path)
        with _lock:
            f = _S.get("files", {}).get(path) if _S else None
            if f is None or f["state"] == new_state:
                return
            f["state"] = new_state
        _publish()
    except Exception:
        pass


def note(text: str) -> None:
    """One line of what is happening, newest last."""
    try:
        with _lock:
            if not _S or _S.get("status") != "working":
                return
            _S["steps"].append([round(time.time() - _S["started"], 1), str(text)[:300]])
            del _S["steps"][:-_MAX_STEPS]
        _publish()
    except Exception:
        pass


def output(text: str) -> None:
    """What running the code printed."""
    try:
        with _lock:
            if not _S:
                return
            _S["output"] = str(text or "")[-_MAX_OUTPUT:]
        _publish()
    except Exception:
        pass


def folder(path: str | Path) -> None:
    """Where the files live, once that is known."""
    try:
        with _lock:
            if not _S:
                return
            _S["folder"] = str(path or "")
        _publish()
    except Exception:
        pass


def finish(status: str = "done", summary: str = "") -> None:
    """The work is over: 'done' or 'failed'."""
    try:
        with _lock:
            if not _S:
                return
            _S["status"] = "failed" if status == "failed" else "done"
            if summary:
                _S["summary"] = str(summary)[:400]
            for f in _S["files"].values():
                if f["state"] in ("writing", "fixing"):
                    f["state"] = "done" if _S["status"] == "done" else "failed"
        _publish()
    except Exception:
        pass
