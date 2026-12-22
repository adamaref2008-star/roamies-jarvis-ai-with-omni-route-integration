"""core/mediakind.py — is what's playing a song or a video?

Goes by what the player tells Windows: the app, the type, the title, the artist (a browser gives
the channel) and the album. When unsure it says video, so the dancing doesn't interrupt one.
"""
from __future__ import annotations

import re

MUSIC_APPS = ("spotify", "applemusic", "itunes", "zunemusic", "foobar", "musicbee", "aimp", "winamp",
              "tidal", "deezer", "anghami", "amazonmusic", "amazon music", "youtube music", "soundcloud", "pandora")
VIDEO_APPS = ("netflix", "disney", "primevideo", "zunevideo", "hulu", "plex", "kodi", "twitch", "obs")
_SONG = re.compile(
    r"official (music )?(video|audio|visuali[sz]er)|music video|\blyrics?\b|\blyric video\b|\bremix\b|"
    r"\blo-?fi\b|\b(feat|ft)\.|\bsoundtrack\b|\bost\b|\binstrumental\b|\bplaylist\b|\bfull album\b|"
    r"\bnightcore\b|\bslowed\b|\bbeats to\b|\bacoustic\b|\bkaraoke\b")
_NOT_SONG = re.compile(
    r"\b(episode|ep\.|trailer|tutorial|how to|review|reaction|podcast|interview|lecture|lesson|"
    r"gameplay|walkthrough|let'?s play|highlights|news|vlog|explained|documentary|unboxing)\b")


_ARTIST_DASH_SONG = re.compile(r"^[^|:]{2,60}\s[-–—]\s[^|:]{2,80}$")


def key_of(info: dict) -> str:
    """What a correction is remembered under: the artist or channel, else the title."""
    return " ".join((info.get("artist") or info.get("title") or "").lower().split())


def classify(info: dict, learned: dict | None = None) -> str:
    app, title, artist, album = (str(info.get(k) or "").lower() for k in ("app", "title", "artist", "album"))
    told = (learned or {}).get(key_of(info))
    if told in ("music", "video"):
        return told
    if any(name in app for name in VIDEO_APPS):
        return "video"
    if any(name in app for name in MUSIC_APPS):
        return "video" if "podcast" in f"{title} {album}" else "music"
    if _NOT_SONG.search(title):
        return "video"
    if album or artist.endswith(" - topic") or "vevo" in artist or "records" in artist or _SONG.search(title) \
            or _ARTIST_DASH_SONG.search(title):
        return "music"
    return "video"                               # type alone is no help: browsers call most things music
