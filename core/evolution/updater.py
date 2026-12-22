"""
core/evolution/updater.py — official updates, installed safely, undone if they break.

STANDARD LIBRARY ONLY. The launcher imports this before anything else, so it
must keep working even when the app's own packages are broken.

WHERE UPDATES COME FROM
    The project's GitHub repository (config: update_repo, default below), branch
    main. "Is there an update?" is one API call for the latest commit; the code
    comes as GitHub's zip of that commit, over HTTPS. There is no separate
    signing key: trust rests on GitHub, TLS and the repository's own access
    control, and every update is compile-checked before it is installed.

WHAT AN INSTALL DOES
    1. stage     download and unpack the new version beside the app, and
                 compile every Python file in it — nothing is touched yet
    2. diff      only files whose contents changed are installed (one
                 component's fix is one or two files, not the whole app)
    3. snapshot  every file about to be replaced or removed is copied to
                 memory/evolution/backups/<time>/ first
    4. install   each file is written beside its target and swapped in
                 (os.replace), so no file is ever half-written
    5. verify    the launcher watches the next start; if the app crashes in
                 its first 90 seconds, the snapshot is put back (rollback) and
                 that version is never installed again

NEVER TOUCHED: config/ (your keys and settings), memory/ (everything the
assistant knows and has saved), and any file the update did not ship.

The same snapshot/install/verify path installs The Engineer's approved
improvements (kind="engineer"), so they roll back the same way.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
EVO = ROOT / "memory" / "evolution"
VERSION = EVO / "version.json"
BACKUPS = EVO / "backups"
STAGING = EVO / "staging"
DEFAULT_REPO = "adamaref2008-star/roamies-jarvis-ai-with-omni-route-integration"
NEVER = ("config/", "memory/", ".git/", "__pycache__/", ".lab/")
KEEP_BACKUPS = 4
UA = {"User-Agent": "mark-lviii-updater"}


# ── state ───────────────────────────────────────────────────────────────────
def _cfg() -> dict:
    try:
        return json.loads((ROOT / "config" / "api_keys.json").read_text(encoding="utf-8"))
    except Exception:
        return {}


def repo() -> str:
    return str(_cfg().get("update_repo") or DEFAULT_REPO).strip()


def channel() -> str:
    """auto: install verified updates by itself · ask: download, then ask · off."""
    c = str(_cfg().get("update_channel") or "auto").lower()
    return c if c in ("auto", "ask", "off") else "auto"


def state() -> dict:
    try:
        return json.loads(VERSION.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _write_state(st: dict) -> None:
    EVO.mkdir(parents=True, exist_ok=True)
    tmp = VERSION.with_suffix(".tmp")
    tmp.write_text(json.dumps(st, indent=1), encoding="utf-8")
    os.replace(tmp, VERSION)


def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def _allowed(rel: str) -> bool:
    r = rel.replace("\\", "/")
    if r.endswith((".pyc", ".pyo")):
        return False
    parts = r.split("/")
    # config/ and memory/ hold a few shipped code files (the settings and memory
    # managers, the icon) beside the owner's own data. Only those top-level code
    # files are the updater's business; everything else in there is never touched.
    if parts[0] in ("config", "memory"):
        return len(parts) == 2 and parts[1].endswith((".py", ".ico")) and parts[1] != "api_keys.json"
    return not any(r.startswith(n) or f"/{n}" in r for n in NEVER)


# ── checking ────────────────────────────────────────────────────────────────
def latest(timeout: float = 15.0) -> dict:
    """The newest commit on main: {"sha","message","date"}."""
    url = f"https://api.github.com/repos/{repo()}/commits/main"
    req = urllib.request.Request(url, headers={**UA, "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read().decode("utf-8"))
    return {"sha": d["sha"], "message": (d.get("commit", {}).get("message") or "").split("\n")[0][:140],
            "date": d.get("commit", {}).get("committer", {}).get("date", "")}


def check() -> dict:
    st = state()
    out = {"current": st.get("sha", ""), "channel": channel()}
    try:
        lt = latest()
    except Exception as e:
        out["error"] = f"couldn't reach the update server: {e}"
        return out
    out.update(latest=lt["sha"], message=lt["message"], date=lt["date"])
    bad = set(st.get("bad", []))
    out["available"] = lt["sha"] != st.get("sha") and lt["sha"] not in bad
    if lt["sha"] in bad:
        out["note"] = "the newest version broke once and was rolled back; it won't be installed again"
    st["last_check"] = time.time()
    st["latest"] = lt
    _write_state(st)
    return out


# ── staging ─────────────────────────────────────────────────────────────────
class Cancelled(Exception):
    pass


def project_size(sha: str, timeout: float = 15.0) -> int:
    """Unpacked bytes of one version, asked before downloading it (0 if unknown)."""
    try:
        url = f"https://api.github.com/repos/{repo()}/git/trees/{sha}?recursive=1"
        req = urllib.request.Request(url, headers={**UA, "Accept": "application/vnd.github+json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            tree = json.loads(r.read().decode("utf-8"))["tree"]
        return sum(int(x.get("size", 0)) for x in tree if x.get("type") == "blob")
    except Exception:
        return 0


def stage(sha: str, timeout: float = 120.0, progress=None, cancelled=None) -> Path:
    """Download and unpack one version, and compile-check it. Returns its folder.

    progress(bytes_so_far, total_or_0) is called as it downloads; cancelled() stops it."""
    STAGING.mkdir(parents=True, exist_ok=True)
    dest = STAGING / sha[:12]
    if (dest / ".ok").exists():
        return dest
    shutil.rmtree(dest, ignore_errors=True)
    zpath = STAGING / f"{sha[:12]}.zip"
    url = f"https://codeload.github.com/{repo()}/zip/{sha}"
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r, open(zpath, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        got = 0
        while True:
            if cancelled and cancelled():
                raise Cancelled()
            chunk = r.read(1 << 16)
            if not chunk:
                break
            f.write(chunk)
            got += len(chunk)
            if progress:
                progress(got, total)
    return stage_zip(zpath, dest)


def stage_zip(zpath: Path, dest: Path) -> Path:
    """Unpack a release zip (one top folder) into dest and compile-check it."""
    with zipfile.ZipFile(zpath) as z:
        bad = z.testzip()
        if bad:
            raise ValueError(f"the download is corrupt ({bad})")
        names = z.namelist()
        top = names[0].split("/")[0] + "/" if names and "/" in names[0] else ""
        for n in names:
            rel = n[len(top):] if top and n.startswith(top) else n
            if not rel or rel.endswith("/") or ".." in Path(rel).parts or not _allowed(rel):
                continue
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(n) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
    errors = compile_tree(dest)
    if errors:
        shutil.rmtree(dest, ignore_errors=True)
        raise ValueError("the update doesn't compile: " + "; ".join(errors[:3]))
    (dest / ".ok").write_text("ok")
    try:
        zpath.unlink()
    except Exception:
        pass
    return dest


def compile_tree(folder: Path) -> list[str]:
    errors = []
    for p in folder.rglob("*.py"):
        rel = p.relative_to(folder).as_posix()
        if not _allowed(rel):
            continue
        try:
            compile(p.read_bytes(), str(p), "exec", dont_inherit=True)   # syntax only; writes nothing
        except (SyntaxError, ValueError) as e:
            errors.append(f"{rel}: {e.__class__.__name__}: {str(e)[:120]}")
    return errors


# ── installing ──────────────────────────────────────────────────────────────
def changes(src: Path) -> tuple[list[str], list[str]]:
    """(changed or new files, files the last install shipped that are gone now)."""
    st = state()
    shipped = set(st.get("files", {}).keys())
    changed, present = [], set()
    for p in src.rglob("*"):
        if not p.is_file() or p.name == ".ok":
            continue
        rel = p.relative_to(src).as_posix()
        if not _allowed(rel):
            continue
        present.add(rel)
        cur = ROOT / rel
        if not cur.exists() or _sha256(cur) != _sha256(p):
            changed.append(rel)
    removed = sorted(r for r in shipped - present if _allowed(r) and (ROOT / r).exists())
    return sorted(changed), removed


def install_files(files: dict[str, Path], removed: list[str], kind: str, label: str,
                  sha: str = "") -> dict:
    """Snapshot, then swap in `files` (rel → source path) and remove `removed`.
    Marks the install as pending verification by the launcher."""
    for rel in list(files) + list(removed):
        if not _allowed(rel):
            raise ValueError(f"refusing to touch {rel}")
    st = state()
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bdir = BACKUPS / f"{stamp}-{kind}"
    n = 1
    while bdir.exists():                       # two installs in one second keep two snapshots
        n += 1
        bdir = BACKUPS / f"{stamp}-{kind}-{n}"
    bdir.mkdir(parents=True, exist_ok=True)
    added = []
    for rel in list(files) + removed:
        cur = ROOT / rel
        if cur.exists():
            (bdir / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(cur, bdir / rel)
        else:
            added.append(rel)
    meta = {"kind": kind, "label": label, "time": time.time(), "added": added,
            "replaced": [r for r in files if r not in added], "removed": removed,
            "prev_sha": st.get("sha", ""), "prev_files": st.get("files", {})}
    (bdir / ".backup.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    for rel, src in files.items():
        dst = ROOT / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_name(dst.name + ".evo-new")
        shutil.copy2(src, tmp)
        os.replace(tmp, dst)
    for rel in removed:
        try:
            (ROOT / rel).unlink()
        except Exception:
            pass
    shipped = dict(st.get("files", {}))
    for rel in files:
        shipped[rel] = _sha256(ROOT / rel)
    for rel in removed:
        shipped.pop(rel, None)
    if kind == "update":
        st["sha"] = sha
    st.update(files=shipped, pending={"kind": kind, "label": label, "backup": str(bdir),
                                      "sha": sha, "time": time.time()})
    hist = st.get("history", [])
    hist.append({"time": time.time(), "kind": kind, "label": label, "sha": sha,
                 "files": len(files), "removed": len(removed), "backup": bdir.name})
    st["history"] = hist[-50:]
    _write_state(st)
    _prune()
    return {"installed": len(files), "removed": len(removed), "backup": str(bdir)}


def install_update(src: Path, sha: str, message: str = "") -> dict:
    changed, removed = changes(src)
    if not changed and not removed:
        st = state()
        st["sha"] = sha
        _write_state(st)
        return {"installed": 0, "removed": 0}
    return install_files({r: src / r for r in changed}, removed, "update", message or sha[:7], sha)


def verified() -> None:
    """The launcher saw the app run healthily after an install."""
    st = state()
    if st.get("pending"):
        st["last_good"] = st["pending"]
        st.pop("pending", None)
        _write_state(st)


def rollback(reason: str = "") -> dict:
    """Undo the most recent install (update or Engineer change) from its snapshot."""
    st = state()
    hist = st.get("history", [])
    target = st.get("pending") or (hist[-1] if hist else None)
    if not target:
        return {"error": "nothing to roll back"}
    bdir = Path(target["backup"]) if "/" in str(target.get("backup", "")) or "\\" in str(target.get("backup", "")) \
        else BACKUPS / str(target.get("backup", ""))
    try:
        meta = json.loads((bdir / ".backup.json").read_text(encoding="utf-8"))
    except Exception:
        return {"error": "the snapshot for that change is missing"}
    for rel in meta["replaced"] + meta["removed"]:
        src = bdir / rel
        if src.exists():
            dst = ROOT / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            tmp = dst.with_name(dst.name + ".evo-old")
            shutil.copy2(src, tmp)
            os.replace(tmp, dst)
    for rel in meta["added"]:
        try:
            (ROOT / rel).unlink()
        except Exception:
            pass
    if meta["kind"] == "update" and target.get("sha"):
        st["bad"] = sorted(set(st.get("bad", [])) | {target["sha"]})
    st["sha"] = meta.get("prev_sha", st.get("sha", ""))
    st["files"] = meta.get("prev_files", st.get("files", {}))
    st.pop("pending", None)
    hist.append({"time": time.time(), "kind": "rollback", "label": f"undid {meta['label']}"
                 + (f" ({reason})" if reason else ""), "backup": bdir.name})
    st["history"] = hist[-50:]
    st["notice"] = f"Rolled back {meta['kind']} '{meta['label']}'" + (f": {reason}" if reason else "")
    _write_state(st)
    return {"rolled_back": meta["label"], "kind": meta["kind"]}


def _prune() -> None:
    try:
        dirs = sorted((d for d in BACKUPS.iterdir() if d.is_dir()), key=lambda d: d.stat().st_mtime)
        for d in dirs[:-KEEP_BACKUPS]:
            shutil.rmtree(d, ignore_errors=True)
        for d in STAGING.iterdir():
            if d.is_dir():
                shutil.rmtree(d, ignore_errors=True)
    except Exception:
        pass


def auto_update(log=print) -> str:
    """What the launcher runs before starting the app. Never raises."""
    try:
        ch = channel()
        if ch == "off":
            return ""
        st = state()
        flag = EVO / "install_now"
        forced = flag.exists()
        if not forced and time.time() - st.get("last_check", 0) < 6 * 3600:
            return ""
        info = check()
        if info.get("error") or not info.get("available"):
            if forced and not info.get("error"):            # offline: try again next start
                flag.unlink(missing_ok=True)
            return ""
        if ch == "ask" and not forced:
            st = state()
            st["offer"] = {"sha": info["latest"], "message": info.get("message", "")}
            _write_state(st)
            return ""
        src = stage(info["latest"])
        res = install_update(src, info["latest"], info.get("message", ""))
        flag.unlink(missing_ok=True)
        st = state()
        st.pop("offer", None)
        st["notice"] = f"Updated to {info['latest'][:7]}: {info.get('message', '')} ({res['installed']} files)"
        _write_state(st)
        log(f"[Updater] installed {info['latest'][:7]} ({res['installed']} files)")
        return st["notice"]
    except Exception as e:
        log(f"[Updater] skipped: {e}")
        return ""
