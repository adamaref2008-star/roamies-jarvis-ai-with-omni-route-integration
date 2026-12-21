"""
core/evolution/integrate.py — LIVE INTEGRATION: give Ultron files, he fits them in.

    "Ultron, integrate C:\\Users\\me\\Downloads\\New-Ultron-GamePilot.zip"

You ask Claude (or anyone) for a feature, get a ZIP or some files, and hand
them over. Ultron:

  1. UNPACKS safely   .zip (built in), .7z / .rar (if 7-Zip is installed), or a
                      folder — every path checked so nothing lands outside the
                      staging area. Nothing in the archive is run while unpacking.
  2. PLACES each file  a full project copy maps 1:1; a loose file goes where a file
                      of that name already lives, or to plugins/ / actions/ when
                      it is shaped like one; anything else is reported, not guessed
  3. CHECKS            new vs changed vs unchanged; protected files (safety, update,
                      recovery code) and config/ or memory/ are REFUSED; a scan
                      flags risky code (running programs, deleting files, network
                      calls, eval/exec, obfuscated payloads) for you to see; new
                      packages it needs are listed, never installed silently
  4. TESTS             in a lab copy of the app: everything compiles, every plugin
                      still loads (no fewer than before), the test suites pass,
                      plus any tests that came in the package. Note that these
                      checks import the new code, so only integrate packages from
                      a source you trust (like your own Claude chats).
  5. INSTALLS          after CONFIRM (evolution mode "ask"), or by itself when the
                      mode is autopilot/full and nothing was flagged. Every
                      replaced file is backed up first; the app restarts (plugins
                      are loaded at start), and the launcher rolls it all back if
                      it fails to start. "Undo the last integration" = rollback.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
import uuid
import zipfile
from pathlib import Path

from core.evolution import updater, engineer

ROOT = updater.ROOT
DIR = ROOT / "memory" / "integrations"
SKIP_PARTS = {"__pycache__", ".git", ".lab", "node_modules", ".venv", "venv", ".idea", ".vscode"}
RISKY = [
    (r"\bsubprocess\b|\bos\.system\b|\bos\.popen\b|\bPopen\b", "runs other programs"),
    (r"\bshutil\.rmtree\b|\bos\.remove\b|\bos\.unlink\b|\.unlink\(|\brmdir\b", "deletes files"),
    (r"\beval\(|\bexec\(|__import__\(|\bcompile\(", "runs code built at runtime"),
    (r"base64\.b64decode|codecs\.decode|zlib\.decompress|marshal\.loads", "decodes hidden data"),
    (r"\brequests\.|urllib\.request|http\.client|\bsocket\.|websocket|aiohttp", "uses the network"),
    (r"\bctypes\b|winreg|_winreg", "touches Windows internals or the registry"),
    (r"api_keys\.json|secretstore|\bpassword\b|\btoken\b", "touches keys, passwords or tokens"),
]


def _seven_zip() -> str:
    for c in (shutil.which("7z"), shutil.which("7za"), r"C:\Program Files\7-Zip\7z.exe",
              r"C:\Program Files (x86)\7-Zip\7z.exe"):
        if c and Path(c).exists():
            return c
    return ""


def unpack(src: Path, dest: Path) -> Path:
    """Into dest, safely. Returns the folder holding the package's contents."""
    dest.mkdir(parents=True, exist_ok=True)
    ext = src.suffix.lower()
    if src.is_dir():
        shutil.copytree(src, dest / "pkg", ignore=shutil.ignore_patterns(*SKIP_PARTS))
        out = dest / "pkg"
    elif ext == ".zip":
        out = dest / "pkg"
        with zipfile.ZipFile(src) as z:
            for n in z.namelist():
                if n.endswith("/"):
                    continue
                target = (out / n).resolve()
                if out.resolve() not in target.parents:
                    raise ValueError(f"the archive tries to write outside its folder ({n})")
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(n) as a, open(target, "wb") as b:
                    shutil.copyfileobj(a, b)
    elif ext in (".7z", ".rar"):
        exe = _seven_zip()
        if not exe:
            raise ValueError(f"{ext} files need 7-Zip (free, 7-zip.org); or send a .zip")
        out = dest / "pkg"
        out.mkdir(parents=True, exist_ok=True)
        r = subprocess.run([exe, "x", "-y", f"-o{out}", str(src)], capture_output=True, text=True, timeout=300)
        if r.returncode != 0:
            raise ValueError("7-Zip couldn't open it: " + (r.stderr or r.stdout)[-300:])
        for p in out.rglob("*"):
            if out.resolve() not in p.resolve().parents and p.resolve() != out.resolve():
                raise ValueError("the archive tries to write outside its folder")
    else:
        out = dest / "pkg"
        out.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, out / src.name)
    # one wrapping folder ("Mark-LVIII-Ultron/…", "feature/…") is peeled off
    while True:
        kids = [k for k in out.iterdir() if k.name not in SKIP_PARTS and not k.name.startswith(".")]
        if len(kids) == 1 and kids[0].is_dir() and not (kids[0].name in ("core", "plugins", "gui", "actions",
                                                                             "dashboard", "providers", "memory")):
            out = kids[0]
        else:
            break
    return out


def _shape(p: Path) -> str:
    if p.suffix != ".py":
        return ""
    t = p.read_text(encoding="utf-8", errors="replace")
    if re.search(r"^PLUGIN\s*=\s*\{", t, re.M) and re.search(r"^def run\(", t, re.M):
        return "plugins"
    if re.search(r"^TOOL\s*=\s*\{", t, re.M):
        return "actions"
    return ""


def _closest(f: Path, homes: list[str]) -> str:
    """Of several files with this name, the one this file is clearly an edit of."""
    import difflib
    try:
        new = f.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""
    scores = sorted(((difflib.SequenceMatcher(None, new, (ROOT / h).read_text(encoding="utf-8", errors="replace"))
                      .quick_ratio(), h) for h in homes), reverse=True)
    if scores and scores[0][0] > 0.6 and (len(scores) == 1 or scores[0][0] - scores[1][0] > 0.15):
        return scores[0][1]
    return ""


def place(pkg: Path) -> tuple[dict[str, Path], list[str]]:
    """rel path in the app → file in the package; plus files it couldn't place."""
    files = [p for p in pkg.rglob("*") if p.is_file() and not (set(p.relative_to(pkg).parts) & SKIP_PARTS)
             and not p.name.endswith((".pyc", ".pyo"))]
    project = any((pkg / d).is_dir() for d in ("core", "plugins", "gui", "actions")) or (pkg / "main.py").exists()
    mapping, unplaced = {}, []
    by_name: dict[str, list[str]] = {}
    for q in ROOT.rglob("*"):
        if q.is_file() and not (set(q.relative_to(ROOT).parts) & (SKIP_PARTS | {"memory", "config", "models"})):
            by_name.setdefault(q.name, []).append(q.relative_to(ROOT).as_posix())
    for f in files:
        rel = f.relative_to(pkg).as_posix()
        if project:
            mapping[rel] = f
            continue
        homes = by_name.get(f.name, [])
        if len(homes) > 1:                       # same name in two places: go by content
            best = _closest(f, homes)
            homes = [best] if best else homes
        if len(homes) == 1:
            mapping[homes[0]] = f
        elif _shape(f):
            mapping[f"{_shape(f)}/{f.name}"] = f
        elif f.name.startswith("test_") and f.suffix == ".py":
            mapping[f"tests/{f.name}"] = f
        else:
            unplaced.append(rel)
    return mapping, unplaced


def scan(path: Path) -> list[str]:
    if path.suffix != ".py":
        return []
    t = path.read_text(encoding="utf-8", errors="replace")
    return [why for pat, why in RISKY if re.search(pat, t)]


def _reqs(text: str) -> set[str]:
    out = set()
    for line in text.splitlines():
        line = line.split("#")[0].strip()
        if line:
            out.add(re.split(r"[<>=!~;\[ ]", line, 1)[0].strip().lower())
    return out - {""}


def inspect(src: str) -> dict:
    """Unpack, place, scan and test a package. Returns a report (and keeps it as a proposal)."""
    srcp = Path(str(src).strip().strip('"')).expanduser()
    if not srcp.exists():
        return {"ok": False, "error": f"I can't find {srcp}."}
    iid = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]
    work = DIR / iid
    pkg = unpack(srcp, work / "unpacked")
    mapping, unplaced = place(pkg)
    report = {"id": iid, "source": str(srcp), "new": [], "changed": [], "unchanged": [], "refused": [],
              "unplaced": unplaced, "flags": {}, "new_packages": [], "status": "inspected", "created": time.time()}
    keep: dict[str, Path] = {}
    for rel, f in sorted(mapping.items()):
        if rel == "requirements.txt":
            cur = (ROOT / "requirements.txt").read_text(encoding="utf-8") if (ROOT / "requirements.txt").exists() else ""
            report["new_packages"] = sorted(_reqs(f.read_text(encoding="utf-8", errors="replace")) - _reqs(cur))
            continue
        if engineer.protected(rel) or not updater._allowed(rel):
            report["refused"].append(rel)
            continue
        cur = ROOT / rel
        if cur.exists() and cur.read_bytes() == f.read_bytes():
            report["unchanged"].append(rel)
            continue
        (report["changed"] if cur.exists() else report["new"]).append(rel)
        fl = scan(f)
        if fl:
            report["flags"][rel] = fl
        keep[rel] = f
    if not keep:
        report["status"] = "nothing to install"
        _save(work, report)
        return {"ok": True, **report}
    # stage the files, then test them in a lab copy of the app
    staged = work / "files"
    for rel, f in keep.items():
        (staged / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(f, staged / rel)
    lab = engineer.make_lab("integ-" + iid)
    try:
        base = engineer.run_checks(lab)
        for rel in keep:
            (lab / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(staged / rel, lab / rel)
        chk = engineer.run_checks(lab, base.get("plugins"))
        report["checks"] = chk
        report["ok_to_install"] = bool(chk["ok"])
        report["status"] = "ready" if chk["ok"] else "failed checks"
    finally:
        shutil.rmtree(lab, ignore_errors=True)
    shutil.rmtree(work / "unpacked", ignore_errors=True)
    _save(work, report)
    return {"ok": True, **report}


def _save(work: Path, report: dict) -> None:
    work.mkdir(parents=True, exist_ok=True)
    (work / "report.json").write_text(json.dumps(report, indent=1, default=str), encoding="utf-8")


def load(iid: str) -> dict:
    return json.loads((DIR / iid / "report.json").read_text(encoding="utf-8"))


def install(iid: str, player=None) -> str:
    rep = load(iid)
    if rep.get("status") != "ready":
        return f"That package isn't ready to install ({rep.get('status')})."
    files = {rel: DIR / iid / "files" / rel for rel in rep["new"] + rep["changed"]}
    if any(engineer.protected(r) for r in files):
        return "Refused: it touches protected files."
    res = updater.install_files(files, [], "integration", Path(rep["source"]).name)
    errs = updater.compile_tree(ROOT)
    if errs:
        updater.rollback("it didn't compile once installed")
        rep["status"] = "rolled back"
        _save(DIR / iid, rep)
        return "It didn't compile once installed, so I undid it."
    rep["status"] = "installed"
    _save(DIR / iid, rep)
    from core import evolution
    restarted = evolution.request_restart(player)
    return (f"Integrated {res['installed']} files from {Path(rep['source']).name}. "
            + ("Restarting to load it; if it fails to start, the launcher undoes it."
               if restarted else "Restart me to load it."))


def describe(rep: dict) -> str:
    if not rep.get("ok", True):
        return rep.get("error", "failed")
    lines = [f"Package {Path(rep['source']).name}: {len(rep['new'])} new, {len(rep['changed'])} changed, "
             f"{len(rep['unchanged'])} already the same."]
    if rep["new"]:
        lines.append("New: " + ", ".join(rep["new"][:12]))
    if rep["changed"]:
        lines.append("Changed: " + ", ".join(rep["changed"][:12]))
    if rep["refused"]:
        lines.append("REFUSED (protected or your data): " + ", ".join(rep["refused"][:10]))
    if rep["unplaced"]:
        lines.append("Couldn't tell where these go, so I left them out: " + ", ".join(rep["unplaced"][:10]))
    if rep["flags"]:
        lines.append("Worth a look: " + "; ".join(f"{k} {', '.join(v)}" for k, v in list(rep["flags"].items())[:8]))
    if rep["new_packages"]:
        lines.append("It needs packages you don't have: " + ", ".join(rep["new_packages"])
                     + " (install them with pip before it will work).")
    chk = rep.get("checks")
    if chk:
        lines.append("Checks: " + ("ALL PASSED" if chk["ok"] else "FAILED — " + "; ".join(
            f"{s['name']}: {s['detail'][:160]}" for s in chk["steps"] if not s["ok"])))
    return "\n".join(lines)
