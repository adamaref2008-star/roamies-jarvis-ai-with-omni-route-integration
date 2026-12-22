"""Keeps an installed app's private Python packages in step with requirements.txt.

Used by the installer and by launcher.py after an update. Standard library only.
"""
from __future__ import annotations

import hashlib
import os
import subprocess
from pathlib import Path


def python_in(env: Path, windowed: bool = False) -> Path:
    if os.name == "nt":
        return env / "Scripts" / ("pythonw.exe" if windowed else "python.exe")
    return env / "bin" / "python"


def _digest(requirements: Path) -> str:
    return hashlib.sha256(requirements.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def needed(app: Path, env: Path) -> bool:
    stamp = env / ".requirements"
    return not stamp.exists() or stamp.read_text().strip() != _digest(app / "requirements.txt")


def sync(app: Path, env: Path, uv: str, log=print) -> list[str]:
    """Install what requirements.txt lists. Returns the lines that would not install."""
    requirements = app / "requirements.txt"
    base = [uv, "pip", "install", "--python", str(python_in(env))]
    failed: list[str] = []
    if subprocess.run(base + ["-r", str(requirements)]).returncode != 0:
        log("One package would not install, so they are being installed one at a time...")
        for line in requirements.read_text(encoding="utf-8").splitlines():
            spec = line.split("#")[0].strip()
            if spec and subprocess.run(base + [spec]).returncode != 0:
                failed.append(spec)
    core_ok = subprocess.run([str(python_in(env)), "-c", "import PyQt6, numpy, google.genai"]).returncode == 0
    if core_ok:                                   # leave no stamp on a broken set, so it is retried
        (env / ".requirements").write_text(_digest(requirements))
    else:
        failed.append("the core packages (check your internet connection, then start Ultron again)")
    return failed
