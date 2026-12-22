"""The installed app's starter. Run by the bundled `uv`, so no Python is needed beforehand.

    first time  copies the code into your user folder and builds a private Python environment
    every time  starts launcher.py from there (which handles updates and rollback)

The code lives in a folder you own, so "install the update" keeps working. Starting this again
never overwrites newer code, your settings or your memory.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def home() -> Path:
    if os.environ.get("ULTRON_HOME"):
        return Path(os.environ["ULTRON_HOME"])
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "Ultron"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Ultron"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "ultron"


def install_code(payload: Path, app: Path, repair: bool = False) -> bool:
    """Copy the shipped code in. Returns True if this was a fresh install."""
    fresh = not (app / "main.py").exists()
    if not fresh and not repair:
        return False
    for source in payload.rglob("*"):
        if source.is_dir() or "__pycache__" in source.parts:
            continue
        rel = source.relative_to(payload)
        target = app / rel
        if rel.parts[0] in ("config", "memory") and target.exists() and source.suffix != ".py":
            continue                                        # your data is never replaced
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
    build = payload / "BUILD_SHA"
    version = app / "memory" / "evolution" / "version.json"
    if fresh and build.exists() and not version.exists():
        version.parent.mkdir(parents=True, exist_ok=True)
        version.write_text(json.dumps({"sha": build.read_text().strip()}), encoding="utf-8")
    return fresh


def envsync(app: Path):
    spec = importlib.util.spec_from_file_location("envsync", app / "core" / "envsync.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--payload", required=True)
    ap.add_argument("--uv", required=True)
    ap.add_argument("--setup-only", action="store_true")
    ap.add_argument("--repair", action="store_true")
    args = ap.parse_args()
    root = home()
    app, env = root / "app", root / "env"
    root.mkdir(parents=True, exist_ok=True)
    install_code(Path(args.payload), app, args.repair)
    tools = envsync(app)
    if not tools.python_in(env).exists():
        print("Setting up Ultron for the first time. This downloads a few hundred megabytes.")
        subprocess.run([args.uv, "venv", str(env), "--python", "3.12"], check=True)
    (env / ".uv").write_text(str(Path(args.uv).resolve()), encoding="utf-8")
    if args.repair or tools.needed(app, env):
        failed = tools.sync(app, env, args.uv)
        if failed:
            print("Could not install: " + ", ".join(failed))
            if not (env / ".requirements").exists():
                return 1
        # the browser Ultron drives for web tasks; the app works without it
        subprocess.run([str(tools.python_in(env)), "-m", "playwright", "install", "chromium"])
    if args.setup_only:
        print("Ultron is ready.")
        return 0

    command = [str(tools.python_in(env, windowed=True)), str(app / "launcher.py")]
    os.chdir(app)
    os.environ["PYTHONUTF8"] = "1"                          # emoji must never crash a Windows build
    if os.name == "nt":                                     # hand over, so no console stays open
        subprocess.Popen(command, cwd=app, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
        return 0
    os.execv(command[0], command)                           # stay the same process: keeps permissions
    return 0


if __name__ == "__main__":
    sys.exit(main())
