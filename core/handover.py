"""core/handover.py — change assistants without talking over anyone.

The one leaving finishes its lines, then the cutscene plays and the change is made, and the
newcomer only speaks once its own voice is connected.
"""
from __future__ import annotations

import threading
import time

QUIET = 1.2          # silence that means the line is over
NO_SPEECH = 6.0      # nothing was ever said: don't wait for it
LONGEST = 30.0
leaving = ""          # who is still saying goodbye: their voice and look stay until they finish


def wait_for_goodbye(player, asked_at: float, clock=time.monotonic, sleep=time.sleep) -> None:
    """Returns once the lines requested at `asked_at` have been spoken."""
    state = getattr(player, "speech_state", None)
    if not callable(state):
        sleep(3.0)
        return
    quiet_since = None
    while clock() - asked_at < LONGEST:
        speaking, started = state()
        if speaking:
            quiet_since = None
        else:
            quiet_since = quiet_since or clock()
            if started >= asked_at and clock() - quiet_since >= QUIET:
                return
            if started < asked_at and clock() - asked_at >= NO_SPEECH and clock() - quiet_since >= QUIET:
                return
        sleep(0.1)


def session_mark(player) -> int:
    mark = getattr(player, "session_mark", None)
    return mark() if callable(mark) else 0


def greet(player, words: str, before: int, clock=time.monotonic, sleep=time.sleep) -> None:
    """Say the hello once the new voice's session is up (or after a while regardless).
    A callable is a prepared performance with voices of its own: it just plays."""
    if callable(words):
        words()
        return
    start = clock()
    if callable(getattr(player, "session_mark", None)):
        while clock() - start < 20.0:
            now = session_mark(player)
            if now and now != before and clock() - start >= 1.0:
                break
            sleep(0.2)
        sleep(1.0)                       # let it settle before it is asked to speak
    else:
        sleep(4.5)
    try:
        player.request_say(words)
    except Exception:
        pass


came_from = ""          # who was on when the last switch began


def switch(player, scene, delay: float, apply, args: tuple, before: str = "", first=None) -> None:
    """Goodbye, then scene(), then `delay` later apply(*args). Returns at once."""
    global leaving, came_from
    asked_at, leaving = time.monotonic(), before
    came_from = before

    def run():
        global leaving
        try:
            first() if first else wait_for_goodbye(player, asked_at)
        finally:
            leaving = ""
        scene()
        time.sleep(delay)
        apply(*args)
    threading.Thread(target=run, daemon=True, name="handover").start()
