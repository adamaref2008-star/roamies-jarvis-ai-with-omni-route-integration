"""lectures — the owner's lecture library (core/study/library.py)."""
from __future__ import annotations

PLUGIN = {
    "name": "lectures",
    "description": (
        "The owner's LECTURE LIBRARY: their own lecture PDFs, slides and notes, read and searchable. "
        "'add' (path: a file or a whole folder, e.g. their university folder) reads them in; 'list'; "
        "'search' (query) finds the pages about something across all lectures. Professor, Recall and "
        "Examiner all teach and test from this library."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "add | list | search"},
        "path": {"type": "STRING", "description": "For add: a file or folder path."},
        "query": {"type": "STRING", "description": "For search."}}, "required": []},
    "tier": "core",
    "brief": "The owner's own lectures (PDF/slides/notes), read and searchable.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core.study import library as lib
        p = parameters or {}
        a = str(p.get("action") or "list").lower()
        if a == "add":
            r = lib.add(str(p.get("path") or ""))
            if r.get("error"):
                return r["error"]
            out = f"Read {r['added']} new file(s)" + (f": {', '.join(r['names'][:8])}" if r["names"] else "")
            if r["skipped"]:
                out += f"; {r['skipped']} already in the library"
            if r["failed"]:
                out += f". Couldn't read: {'; '.join(r['failed'][:4])}"
            return out + "."
        if a == "search":
            hits = lib.search(str(p.get("query") or ""), k=5)
            if not hits:
                return "Nothing in your lectures matches that."
            return "\n".join(f"- {h['title']}, page {h['page']}: {h['text'][:160]}…" for h in hits)
        recs = lib.lectures()
        if not recs:
            return "The library is empty. Say which folder your lectures are in and I'll read them."
        return f"{len(recs)} lecture files:\n" + "\n".join(
            f"- {r['title']} ({len(r['pages'])} pages, {r.get('folder', '')})" for r in recs[:40])
    except Exception as e:
        return f"lectures failed: {e}"
