"""Your Roamie jamming: the one by your mouse bobs along while music plays."""
from __future__ import annotations

import time

from core import beat, mediakind, videowatch


def settings() -> dict:
    from memory.config_manager import get_plugin_config
    saved = get_plugin_config("dance")
    return {"on": saved.get("on", True) is not False}


def playing_music() -> bool:
    from memory.config_manager import get_plugin_config
    return (videowatch.status() == "playing"
            and mediakind.classify(videowatch.playing_info(), get_plugin_config("dance").get("learned")) == "music")


def teach(kind: str) -> str:
    """Remember that what is playing now is 'music' or 'video'."""
    from memory.config_manager import get_plugin_config
    key = mediakind.key_of(videowatch.playing_info())
    if not key:
        return "I can't see what's playing right now."
    learned = dict(get_plugin_config("dance").get("learned") or {})
    learned[key] = kind
    save(learned=dict(list(learned.items())[-200:]))
    return f"Got it: {key} counts as {kind} from now on."


def save(**values) -> None:
    from memory.config_manager import save_plugin_config
    save_plugin_config("dance", values)


class Dj:
    """tick() a couple of times a second decides whether to dance; listen() finds the beat."""

    def __init__(self, host, log=print):
        """host() -> the Roamie on screen, or None."""
        self.host, self.log = host, log
        self.dancing, self.quiet_since, self.seen = False, None, ""
        self.meter, self.beat = beat.Meter(), beat.Beat()

    def tick(self, busy: bool, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        self._report()
        playing = settings()["on"] and playing_music()
        self.quiet_since = None if playing else (self.quiet_since or now)
        host = self.host()
        if self.dancing and (busy or host is None or not settings()["on"]
                             or (self.quiet_since and now - self.quiet_since > 2)):
            self.dancing = False
            if host is not None:
                host.js("window.Roamie && Roamie.extras && Roamie.extras.dance(false)")
        elif playing and not busy and host is not None:
            self.dancing = True
            host.js("window.Roamie && Roamie.extras && Roamie.extras.dance(true)")

    def listen(self, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        host = self.host() if self.dancing else None
        if host is not None and self.beat.feed(self.meter.read(now), now):
            host.js("window.Roamie && Roamie.extras && Roamie.extras.beat()")

    def _report(self) -> None:
        """One line in the log for each new track, so a wrong guess can be seen."""
        info = videowatch.playing_info()
        title = info.get("title", "")
        if videowatch.status() != "playing" or not title or title == self.seen:
            return
        self.seen = title
        kind = "music" if playing_music() else "video"
        self.log(f"SYS: Playing '{title}' by '{info.get('artist') or '?'}' ({info.get('app') or '?'}): {kind}.")
