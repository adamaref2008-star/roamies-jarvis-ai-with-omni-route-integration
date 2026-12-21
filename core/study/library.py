"""
core/study/library.py — your lectures, read once and searchable.

    add(path)          a file or a whole folder (PDF, PowerPoint, Word, text)
    find(name)         a lecture by (part of) its name, or the one on screen
    search(query, k)   the k most relevant pages across the library
    pages(lec, a, b)   the text of a page range

Each file is read into pages (PDF pages, slides with their speaker notes,
~1,800-character sections of a document) and cached in memory/study/library.json,
re-read only when the file changes. Search is keyword scoring (BM25), so it is
instant, offline and needs nothing installed.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import threading
import time
from pathlib import Path

from core.study import DIR

INDEX = DIR / "library.json"
EXTS = {".pdf", ".pptx", ".docx", ".txt", ".md"}
_lock = threading.RLock()
_lib: dict | None = None
_WORD = re.compile(r"[a-zA-Z][a-zA-Z\-]{2,}")
_STOP = set("the and for are with that this from have has was were which their there these those into "
            "can not but all any its also may more most such than then them they been being each other "
            "some what when where who will would about after before between both during under over".split())


def _load() -> dict:
    global _lib
    if _lib is None:
        try:
            _lib = json.loads(INDEX.read_text(encoding="utf-8"))
        except Exception:
            _lib = {}
    return _lib


def _save() -> None:
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        tmp = INDEX.with_suffix(".tmp")
        tmp.write_text(json.dumps(_lib, ensure_ascii=False), encoding="utf-8")
        tmp.replace(INDEX)
    except Exception as e:
        print(f"[Library] save failed: {e}")


def _id(path: Path) -> str:
    return hashlib.sha1(str(path.resolve()).lower().encode()).hexdigest()[:12]


# ── reading files ───────────────────────────────────────────────────────────
def _read_pdf(p: Path) -> list[str]:
    try:
        import pdfplumber
        with pdfplumber.open(str(p)) as pdf:
            return [(pg.extract_text() or "") for pg in pdf.pages]
    except Exception:
        pass
    try:
        from pypdf import PdfReader
    except Exception:
        from PyPDF2 import PdfReader
    return [(pg.extract_text() or "") for pg in PdfReader(str(p)).pages]


def _read_pptx(p: Path) -> list[str]:
    from pptx import Presentation
    out = []
    for slide in Presentation(str(p)).slides:
        bits = []
        for sh in slide.shapes:
            if getattr(sh, "has_text_frame", False) and sh.has_text_frame:
                bits.append(sh.text_frame.text)
        try:
            notes = slide.notes_slide.notes_text_frame.text if slide.has_notes_slide else ""
        except Exception:
            notes = ""
        if notes.strip():
            bits.append("Speaker notes: " + notes)
        out.append("\n".join(b for b in bits if b.strip()))
    return out


def _sections(text: str, size: int = 1800) -> list[str]:
    paras = [x for x in re.split(r"\n\s*\n|\n", text) if x.strip()]
    out, cur = [], ""
    for para in paras:
        if len(cur) + len(para) > size and cur:
            out.append(cur)
            cur = ""
        cur += para + "\n"
    if cur.strip():
        out.append(cur)
    return out or [text[:size]]


def _read_docx(p: Path) -> list[str]:
    from docx import Document
    return _sections("\n".join(par.text for par in Document(str(p)).paragraphs))


def read_pages(p: Path) -> list[str]:
    ext = p.suffix.lower()
    if ext == ".pdf":
        pages = _read_pdf(p)
    elif ext == ".pptx":
        pages = _read_pptx(p)
    elif ext == ".docx":
        pages = _read_docx(p)
    else:
        pages = _sections(p.read_text(encoding="utf-8", errors="ignore"))
    return [re.sub(r"[ \t]+", " ", x).strip()[:6000] for x in pages]


# ── the library ─────────────────────────────────────────────────────────────
def add(path: str, limit: int = 400) -> dict:
    """Read a file, or every lecture file under a folder. Returns a summary."""
    root = Path(os.path.expanduser(str(path).strip().strip('"')))
    if not root.exists():
        return {"added": 0, "error": f"{root} doesn't exist"}
    files = [root] if root.is_file() else sorted(
        f for f in root.rglob("*") if f.suffix.lower() in EXTS and not f.name.startswith("~$"))[:limit]
    added, skipped, failed = [], 0, []
    with _lock:
        lib = _load()
        for f in files:
            if f.suffix.lower() not in EXTS:
                continue
            fid = _id(f)
            mt = f.stat().st_mtime
            if fid in lib and lib[fid].get("mtime") == mt:
                skipped += 1
                continue
            try:
                pages = read_pages(f)
            except Exception as e:
                failed.append(f"{f.name}: {str(e)[:60]}")
                continue
            if not any(pages):
                failed.append(f"{f.name}: no readable text (a scanned PDF?)")
                continue
            lib[fid] = {"id": fid, "path": str(f), "title": f.stem, "pages": pages, "mtime": mt,
                        "added": time.time(), "folder": f.parent.name}
            added.append(f.stem)
        _save()
    return {"added": len(added), "names": added[:20], "skipped": skipped, "failed": failed[:10]}


def lectures() -> list[dict]:
    return sorted(_load().values(), key=lambda r: r.get("title", "").lower())


def get(fid: str) -> dict | None:
    return _load().get(fid)


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def find(name: str = "") -> dict | None:
    """A lecture by name. Empty: the document on screen right now (Sentinel)."""
    lib = _load()
    if not name:
        try:
            from core import sentinel
            name = sentinel.state().get("doc") or ""
        except Exception:
            name = ""
        if not name:
            return None
        hit = find(name)
        if hit is None:
            located = locate(name)
            if located:
                add(str(located))
                hit = _load().get(_id(located))
        return hit
    want = _norm(Path(name).stem if "." in name[-6:] else name)
    if not want:
        return None
    best, score = None, 0.0
    for rec in lib.values():
        t = _norm(rec.get("title", ""))
        if t == want:
            return rec
        ws, ts = set(want.split()), set(t.split())
        s = len(ws & ts) / max(1, len(ws)) + (0.5 if want in t or t in want else 0)
        if s > score:
            best, score = rec, s
    return best if score >= 0.6 else None


def locate(name: str, seconds: float = 3.0) -> Path | None:
    """Look for a file called `name` in the usual places (Documents, Desktop,
    Downloads, OneDrive), a few levels deep, for at most a few seconds."""
    stem = _norm(Path(name).stem)
    if not stem:
        return None
    home = Path.home()
    roots = [home / d for d in ("Documents", "Desktop", "Downloads", "OneDrive")] + \
            [p for p in home.glob("OneDrive*") if p.is_dir()]
    end = time.monotonic() + seconds
    for r in roots:
        if not r.is_dir():
            continue
        for dirpath, dirs, files in os.walk(r):
            if time.monotonic() > end:
                return None
            if dirpath.count(os.sep) - str(r).count(os.sep) > 4:
                dirs[:] = []
                continue
            for f in files:
                if Path(f).suffix.lower() in EXTS and _norm(Path(f).stem) == stem:
                    return Path(dirpath) / f
    return None


def _terms(text: str) -> list[str]:
    return [w for w in (m.group(0).lower() for m in _WORD.finditer(text or "")) if w not in _STOP]


def search(query: str, k: int = 5, fid: str = "") -> list[dict]:
    """The k most relevant pages: {"id","title","page","text","score"}."""
    q = set(_terms(query))
    if not q:
        return []
    docs = []
    for rec in _load().values():
        if fid and rec["id"] != fid:
            continue
        for i, pg in enumerate(rec.get("pages", [])):
            if pg:
                docs.append((rec, i, pg, _terms(pg)))
    if not docs:
        return []
    N = len(docs)
    avg = sum(len(d[3]) for d in docs) / N or 1
    df = {t: sum(1 for d in docs if t in set(d[3])) for t in q}
    scored = []
    for rec, i, pg, terms in docs:
        tf = {}
        for t in terms:
            if t in q:
                tf[t] = tf.get(t, 0) + 1
        if not tf:
            continue
        s = 0.0
        for t, f in tf.items():
            idf = math.log(1 + (N - df[t] + 0.5) / (df[t] + 0.5))
            s += idf * f * 2.2 / (f + 1.2 * (0.25 + 0.75 * len(terms) / avg))
        title_bonus = 0.5 * len(q & set(_terms(rec.get("title", ""))))
        scored.append((s + title_bonus, rec, i, pg))
    scored.sort(key=lambda x: -x[0])
    return [{"id": r["id"], "title": r["title"], "page": i + 1, "text": pg, "score": round(s, 2)}
            for s, r, i, pg in scored[:k]]


def pages(rec: dict, first: int = 1, last: int | None = None, max_chars: int = 14000) -> str:
    """Pages first..last (1-based) as one labelled text, capped."""
    pgs = rec.get("pages", [])
    last = min(len(pgs), last or len(pgs))
    out, n = [], 0
    for i in range(max(0, first - 1), last):
        chunk = f"[{rec['title']} — page {i + 1}]\n{pgs[i]}\n"
        if n + len(chunk) > max_chars:
            break
        out.append(chunk)
        n += len(chunk)
    return "\n".join(out)


def grounding(topic: str = "", lecture: str = "", max_chars: int = 9000) -> tuple[str, list[str]]:
    """Text to teach or test from: a named lecture (or the one on screen),
    narrowed to the pages about `topic` when given. Returns (text, sources)."""
    rec = find(lecture) if lecture else (find("") if not topic else None)
    if rec is not None:
        if topic:
            hits = search(topic, k=6, fid=rec["id"])
            if hits:
                hits.sort(key=lambda h: h["page"])
                text = "\n".join(f"[{h['title']} — page {h['page']}]\n{h['text']}" for h in hits)[:max_chars]
                return text, [f"{h['title']} p.{h['page']}" for h in hits]
        return pages(rec, max_chars=max_chars), [rec["title"]]
    hits = search(topic or lecture, k=6)
    if hits:
        text = "\n".join(f"[{h['title']} — page {h['page']}]\n{h['text']}" for h in hits)[:max_chars]
        return text, [f"{h['title']} p.{h['page']}" for h in hits]
    return "", []
