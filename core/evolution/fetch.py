"""The download behind the update screen: runs beside the app and reports numbers.

Nothing in the running app is replaced. The launcher installs what was downloaded
the next time the app starts, with its usual backup and rollback.
"""
from __future__ import annotations

import shutil
import threading
import time

from core.evolution import updater

ZIP_RATIO = 0.77         # this project's zip is about this much of its unpacked size


class Fetch:
    def __init__(self) -> None:
        self.phase = "checking"    # checking downloading unpacking ready current failed cancelled
        self.error = ""
        self.message = ""
        self.got = self.total = 0
        self.exact = False         # total came from the server, not an estimate
        self.unpacked = 0
        self.changed_files = 0
        self.changed_bytes = 0
        self.new_packages = False
        self.free = shutil.disk_usage(updater.ROOT).free
        self.started = 0.0
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True, name="update-download")

    def start(self) -> "Fetch":
        self.thread.start()
        return self

    def cancel(self) -> None:
        self._stop.set()

    @property
    def busy(self) -> bool:
        return self.phase in ("checking", "downloading", "unpacking")

    @property
    def needed(self) -> int:
        """Disk space the update wants while installing: download, unpacked copy, backup."""
        return int(self.total + self.unpacked * 2)

    def fraction(self) -> float:
        if self.phase == "ready":
            return 1.0
        if self.phase == "unpacking":
            return 0.95
        if not self.total:
            return 0.0
        return min(0.9, 0.9 * self.got / self.total)

    def seconds_left(self) -> float | None:
        """None until there is enough of the download to judge the speed from."""
        elapsed = time.monotonic() - self.started if self.started else 0.0
        if self.phase != "downloading" or elapsed < 1.0 or not self.got or not self.total:
            return None
        return max(0.0, (self.total - self.got) / (self.got / elapsed))

    def _progress(self, got: int, total: int) -> None:
        self.got = got
        if total:
            self.total, self.exact = total, True
        elif got > self.total:
            self.total = int(got * 1.1)                 # the estimate was low: move it

    def _run(self) -> None:
        try:
            info = updater.check()
            if info.get("error"):
                raise RuntimeError(info["error"])
            if not info.get("available"):
                self.phase = "current"
                return
            sha, self.message = info["latest"], info.get("message", "")
            self.unpacked = updater.project_size(sha)
            self.total = int(self.unpacked * ZIP_RATIO)
            if self.unpacked and self.needed > self.free:
                raise RuntimeError("there isn't enough free disk space")
            self.phase, self.started = "downloading", time.monotonic()
            src = updater.stage(sha, progress=self._progress, cancelled=self._stop.is_set)
            self.phase = "unpacking"
            self.total, self.exact = self.got or self.total, True
            changed, _removed = updater.changes(src)
            self.changed_files = len(changed)
            self.changed_bytes = sum((src / r).stat().st_size for r in changed)
            self.unpacked = sum(p.stat().st_size for p in src.rglob("*") if p.is_file())
            self.new_packages = "requirements.txt" in changed
            if self._stop.is_set():
                raise updater.Cancelled()
            updater.EVO.mkdir(parents=True, exist_ok=True)
            (updater.EVO / "install_now").write_text("1")
            self.phase = "ready"
        except updater.Cancelled:
            self.phase = "cancelled"
        except Exception as e:
            self.error, self.phase = str(e), "failed"
