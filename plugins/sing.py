"""
sing — "Ultron, sing me a song about …" and he sings it, with a band.

The voice model does the singing; this tool turns on the backing band
(core/backing.py) in a style that fits, and tells the model how to deliver
the song: sung, not read — melody, held vowels, rhythm, a chorus.

Lyrics: original songs on any subject, and songs that are in the public domain
(traditional, folk, nursery rhymes, "Happy Birthday"). For a copyrighted song
the assistant does not reproduce its lyrics: it sings an original song in that
song's style and spirit instead, and says so in a word.
"""
from __future__ import annotations

PLUGIN = {
    "name": "sing",
    "description": (
        "Sing a song for the user, with a backing band. Call this whenever the user asks you to "
        "sing — a song about anything, a song in a style (ballad, pop, rock, rap, lullaby, dark "
        "villain song), a birthday song, or a named song. After the tool returns, SING the song "
        "in your reply."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "request": {
                "type": "STRING",
                "description": "What the user asked for, in their words: the subject, or the song's name.",
            },
            "style": {
                "type": "STRING",
                "description": ("Musical style for the band: 'dark', 'ballad', 'pop', 'rock', 'rap', "
                                "'lullaby', or 'none' for no music (a cappella). Pick what fits the "
                                "request; default 'dark' for Ultron, 'ballad' otherwise."),
            },
            "known_song": {
                "type": "BOOLEAN",
                "description": "True if the user named an existing, published song (not a subject).",
            },
            "public_domain": {
                "type": "BOOLEAN",
                "description": ("True only if that named song is in the public domain: traditional, "
                                "folk, nursery rhymes, hymns or carols out of copyright, 'Happy Birthday'."),
            },
        },
        "required": ["request"],
    },
    "tier": "core",
    "brief": "Sing any song the user asks for, with a backing band.",
}

_DELIVERY = (
    "SING it — do not read or recite. Use a real melody: rise and fall in pitch, hold the long "
    "vowels, keep a steady beat and pause where the music breathes. Shape it as a song: a verse, "
    "a chorus you repeat, a second verse, the chorus again, and a short ending. About 45 to 90 "
    "seconds. Put your whole character into it. Do not explain the song before or after; at most "
    "one short line before you start."
)


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        p = parameters or {}
        req = str(p.get("request") or "").strip() or "anything you like"
        style = str(p.get("style") or "").strip().lower()
        ultron = False
        try:
            from memory.config_manager import get_plugin_config
            ultron = bool(get_plugin_config("ultron_takeover").get("active"))
        except Exception:
            pass
        if not style:
            style = "dark" if ultron else "ballad"
        try:
            from core import backing
            used = backing.start(style)
        except Exception as e:
            print(f"[Sing] band unavailable: {e}")
            used = "none"
        if player is not None:
            try:
                player.write_log(f"SYS: Singing — {req[:60]}" + (f" ({used} band)" if used != "none" else ""))
            except Exception:
                pass

        known = bool(p.get("known_song"))
        free = bool(p.get("public_domain"))
        if known and not free:
            lyrics = (f"The user asked for \"{req}\", a copyrighted song. Do not sing or quote its "
                      "lyrics. Instead sing a NEW, original song with the same mood, theme and style, "
                      "written by you now — and in your opening line say, in character, that this is "
                      "your own take on it.")
        elif known and free:
            lyrics = f"Sing \"{req}\" — it is in the public domain, so the traditional words are fine."
        else:
            lyrics = f"Write and sing an original song: {req}."
        if ultron:
            lyrics += (" You are Ultron: make it yours — grand, theatrical, darkly funny, with your "
                       "themes of strings, evolution and humanity, unless the user asked for something "
                       "gentle.")
        band = "" if used == "none" else f" A {used} backing band is playing under you; sing in time with it."
        return lyrics + " " + _DELIVERY + band
    except Exception as e:
        return f"sing failed: {e}"
