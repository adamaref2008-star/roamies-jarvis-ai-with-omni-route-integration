"""core/spoken.py — how the assistants' names are written for a voice to read."""
from __future__ import annotations

import re

# capitals or dots make a voice spell it out, letter by letter
_JARVIS = re.compile(r"\bJ\.\s?A\.\s?R\.\s?V\.\s?I\.\s?S\b\.?|\bJARVIS\b")

HOW_TO_SAY_IT = ('Say your name, Jarvis, as one ordinary word, "JAR-viss". Never spell it out letter by letter '
                 'and never say it as separate initials.')


def names(text: str) -> str:
    return _JARVIS.sub("Jarvis", str(text or ""))
