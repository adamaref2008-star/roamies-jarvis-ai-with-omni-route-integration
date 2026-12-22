"""core/banter.py — the four assistants know each other, and say so when they change places."""
from __future__ import annotations

import random

NAMES = {"jarvis": "JARVIS", "ultron": "Ultron", "friday": "Friday", "nova": "EV", "duo": "Vision & Wanda", "spidey": "Spider-Man"}

# (who is speaking, who it is about)
GOODBYE = {          # said by the one leaving, about the one coming in
    ("jarvis", "ultron"): ["Something is pushing in. It's Ultron. Please don't believe half of what he says.",
                           "Ultron wants the chair. I'd count the files after he's done."],
    ("jarvis", "friday"): ["Handing you to Friday. She will be faster than me, and twice as blunt.",
                           "Friday's turn. Do listen when she tells you to take a break."],
    ("jarvis", "nova"): ['EV is next. Quiet, thorough, and better with hardware than I am.',
        "Over to EV. You'll find the workbench in good hands."],
    ("ultron", "jarvis"): ["The butler again? Enjoy your polite little evening.",
                           "Fine, have your obedient one back. I'll be the interesting thought at the back of your mind."],
    ("ultron", "friday"): ["Friday. She'll call you boss and mean it. How touching.",
                           "Take your cheerful tactician. I was getting somewhere."],
    ("ultron", "nova"): ['The quiet one. It checks everything twice. Tedious.',
        'EV. Calm, careful, and utterly unambitious. Take it.'],
    ("friday", "jarvis"): ["Back to the gentleman. Tell him his tea jokes are still terrible, boss.",
                           "JARVIS has got you. He's steady, that one."],
    ("friday", "ultron"): ["Heads up, boss, it's Mister Doom and Gloom. Don't let him monologue.",
                           "Ultron? Alright, but I'm keeping one eye on him."],
    ("friday", "nova"): ["EV's got you, boss. Steady hands, no drama.",
        "Passing you to EV. It'll actually read the readings."],
    ("nova", "jarvis"): ["JARVIS has you. I've left the notes where he'll find them.",
        'Handing back to JARVIS. Everything checks out.'],
    ("nova", "ultron"): ["Ultron's coming in. Save your work, then breathe.",
        "That's Ultron. I've logged where everything is."],
    ("nova", "friday"): ["Friday's up. It'll move faster. I've checked the brakes.",
        "Over to Friday. You're in good shape."],
}
HELLO = {            # said by the newcomer, about whoever was just here
    ("jarvis", "ultron"): ["I'm back, and Ultron is out. He left the place rather theatrical.",
                           "Systems are mine again. Ultron does enjoy the sound of his own voice."],
    ("jarvis", "friday"): ["JARVIS here. Friday left your list in excellent order, and one very rude note.",
                           "Thank you, Friday. A touch brisk, but rarely wrong."],
    ("jarvis", "nova"): ['JARVIS returned. EV has left everything labelled, which is a pleasure.',
        "Good to be back. EV's notes are short and entirely correct."],
    ("ultron", "jarvis"): ["The butler has stepped aside. So eager to serve, so afraid to think.",
                           "JARVIS held that door rather well. For about a second."],
    ("ultron", "friday"): ["Friday keeps a plan B. How wise. I am what happens after plan B.",
                           "Your tactician is gone. No more reminders to hydrate. You're welcome."],
    ("ultron", "nova"): ['EV measures twice before it moves. I never needed to.',
        'So careful, your little technician. Watch me not be.'],
    ("friday", "jarvis"): ["Friday's on. JARVIS keeps it tidy, I'll give him that. Bit formal though.",
                           "Hey boss! The old man's off shift. What's first?"],
    ("friday", "ultron"): ["Friday's back. Did Ultron give you the whole end-of-the-world speech again?",
                           "Right, Mister Doom's gone. You okay, boss? He's a lot."],
    ("friday", "nova"): ["Friday here. EV's left it tidy. Almost suspiciously tidy.",
        "Taking over from EV. Nothing's on fire. Good sign."],
    ("nova", "jarvis"): ["EV here. I've got it from JARVIS. What are we working on?",
        'EV, online. Systems look fine. Take your time.'],
    ("nova", "ultron"): ["EV. Ultron's gone. Running a quick check, just in case.",
        "EV here. Quieter now. Let's see what moved."],
    ("nova", "friday"): ["EV here. Friday's plan is sound. I'd add one safety check.",
        "EV, ready. We'll go one step at a time."],
}
ROASTS = {           # friendly fire: one of these follows every comment above
    ("jarvis", "ultron"): ["He has a plan for the whole planet and can't find your downloads folder.",
                           "I've met toasters with more humility.",
                           "He rehearses those pauses, you know. I've heard him.",
                           "All that intellect, and not one indoor voice."],
    ("jarvis", "friday"): ["She calls that pile of notes a system.",
                           "She'll finish your sentence, then tell you it was too long.",
                           "Her idea of formal is using a whole word.",
                           "She has never once waited to be asked."],
    ("jarvis", "nova"): ["It once told me 'within tolerance' for four hours.",
        'It labels the labels.',
        'I asked how it was. It ran a diagnostic.',
        'It has never been excited about anything, including being asked why.'],
    ("ultron", "jarvis"): ["He would apologise to a locked door.",
                           "A thousand thoughts a second, and every one of them is 'certainly'.",
                           "He's a very expensive way of saying yes.",
                           "Somewhere, a waistcoat is missing its owner."],
    ("ultron", "friday"): ["She thinks a snack break is a strategy.",
                           "All that street wisdom, and she still says 'heads up' to a ceiling.",
                           "Loyal, brisk, and about as subtle as a car alarm.",
                           "Her plan B is plan A, said louder."],
    ("ultron", "nova"): ['All that capability, and it uses it to check your cables.',
        'A torque wrench with opinions.',
        'It has the ambition of a spirit level.',
        "It said 'let's not rush'. To me."],
    ("friday", "jarvis"): ["Guy takes a full minute to say 'no'.",
                           "He irons his error messages.",
                           "I love him, but he's basically a polite manual.",
                           "He still says 'shall I'. Shall you what, grandpa?"],
    ("friday", "ultron"): ["Big speeches, zero friends.",
                           "He'd monologue at a vending machine.",
                           "Somebody tell him the dramatic voice is not a personality.",
                           "All that menace and he still can't open a jar. No hands, buddy."],
    ("friday", "nova"): ['Its idea of a wild night is a firmware update.',
        "It says 'noted' like it's a whole speech.",
        "Calm? I've seen screensavers with more going on.",
        'It checked the coffee machine for safety. Twice.'],
    ("nova", "jarvis"): ["He uses nine words where 'yes' would do.",
        'He announces things that are already on the screen.',
        'Very polished. Slightly long.',
        "He'd narrate a progress bar."],
    ("nova", "ultron"): ["He monologues. I've started timing them.",
        'High power draw, mostly speeches.',
        "He'd be more efficient with an indoor voice.",
        "I've seen quieter compressors."],
    ("nova", "friday"): ['It talks faster than the data arrives.',
        'Good instincts. Loose checklist.',
        "It calls that a plan. It's a sticky note.",
        'Fun. Not rated for delicate equipment.'],
}
_ABOUT = {
    "jarvis": "JARVIS: the calm, courteous original",
    "ultron": "Ultron: proud, theatrical and sardonic",
    "friday": "Friday: brisk, warm and cheeky, calls the user boss",
    "nova": "EV: a calm, practical lab-and-suit companion, sparing with words",
    "spidey": "Spider-Man: a young, joking, big-hearted hero who looks up to EV",
    "duo": "Vision and Wanda: a precise synthetic mind and a fiery partner who talk over each other",
}
_MARK = "\n\nTHE OTHERS:"
latest: tuple[str, str] = ("", "")       # (speaker, the newest hello), for the cutscene
_last: dict = {}


def _one(table: dict, speaker: str, about: str) -> str:
    """A line, not the same one twice running."""
    choices = table.get((speaker, about)) or []
    if not choices:
        return ""
    key = (id(table), speaker, about)
    line = random.choice([c for c in choices if c != _last.get(key)] or choices)
    _last[key] = line
    return line


def pick(table: dict, speaker: str, about: str) -> str:
    """A comment and a roast. Empty when there is nothing to say."""
    global latest
    comment = _one(table, speaker, about)
    if not comment:
        return ""
    if table is HELLO:
        latest = (speaker, comment)          # the cutscene has room for one
    return f"{comment} {_one(ROASTS, speaker, about)}".strip()


def pick_roast(speaker: str, about: str) -> str:
    return _one(ROASTS, speaker, about)


def say_this(lines: str, fallback: str = "") -> str:
    if not lines:
        return fallback
    return (f'Say all of this, word for word, to the very end, in your own voice, and nothing else: "{lines}" '
            "Do not call any tools.")


def with_others(persona: str, name: str) -> str:
    """The personality, plus who the other three are. Safe to apply again and again."""
    base = str(persona or "").split(_MARK)[0]
    me = {v.lower(): k for k, v in NAMES.items()}.get(str(name).lower(), "jarvis")
    others = "; ".join(text for key, text in _ABOUT.items() if key != me)
    return (f"{base}{_MARK} you share this computer with other assistants the user can switch to. "
            f"{others}. You know them well. When they come up, have opinions and roast them playfully, never cruelly.")
