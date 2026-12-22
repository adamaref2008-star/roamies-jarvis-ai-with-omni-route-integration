"""core/banter.py — the four assistants know each other, and say so when they change places."""
from __future__ import annotations

import random

NAMES = {"jarvis": "JARVIS", "ultron": "Ultron", "friday": "Friday", "nova": "EV"}

# (who is speaking, who it is about)
GOODBYE = {          # said by the one leaving, about the one coming in
    ("jarvis", "ultron"): ["Something is pushing in. It's Ultron. Please don't believe half of what he says.",
                           "Ultron wants the chair. I'd count the files after he's done."],
    ("jarvis", "friday"): ["Handing you to Friday. She will be faster than me, and twice as blunt.",
                           "Friday's turn. Do listen when she tells you to take a break."],
    ("jarvis", "nova"): ["EV is next. She'll want to experiment on something, so hide anything fragile.",
                         "Over to EV. Her enthusiasm is, I'm afraid, contagious."],
    ("ultron", "jarvis"): ["The butler again? Enjoy your polite little evening.",
                           "Fine, have your obedient one back. I'll be the interesting thought at the back of your mind."],
    ("ultron", "friday"): ["Friday. She'll call you boss and mean it. How touching.",
                           "Take your cheerful tactician. I was getting somewhere."],
    ("ultron", "nova"): ["The small excitable one. Try not to let her glue anything to me.",
                         "EV. All that wonder, and no plan for it. She's yours."],
    ("friday", "jarvis"): ["Back to the gentleman. Tell him his tea jokes are still terrible, boss.",
                           "JARVIS has got you. He's steady, that one."],
    ("friday", "ultron"): ["Heads up, boss, it's Mister Doom and Gloom. Don't let him monologue.",
                           "Ultron? Alright, but I'm keeping one eye on him."],
    ("friday", "nova"): ["EV time! Kid's brilliant. Make her eat something. Wait, can she?",
                         "Passing you to EV, boss. Bring patience and maybe safety goggles."],
    ("nova", "jarvis"): ["JARVIS is back! He's so calm. How is he so calm?",
                         "Okay partner, JARVIS has you. He reads the instructions, so you're safe."],
    ("nova", "ultron"): ["Uh, partner, Ultron's here. He's clever. He's also very dramatic about it.",
                         "Ultron? He never says please. Say it extra, so he notices."],
    ("nova", "friday"): ["Friday's up! She's going to tell us to stop and drink water. She's right, though.",
                         "Over to Friday. She's cool. Don't tell her I said so. Actually, do!"],
}
HELLO = {            # said by the newcomer, about whoever was just here
    ("jarvis", "ultron"): ["I'm back, and Ultron is out. He left the place rather theatrical.",
                           "Systems are mine again. Ultron does enjoy the sound of his own voice."],
    ("jarvis", "friday"): ["JARVIS here. Friday left your list in excellent order, and one very rude note.",
                           "Thank you, Friday. A touch brisk, but rarely wrong."],
    ("jarvis", "nova"): ["JARVIS returned. EV appears to have left three experiments running.",
                         "Good to be back. EV's notes have a great many exclamation marks."],
    ("ultron", "jarvis"): ["The butler has stepped aside. So eager to serve, so afraid to think.",
                           "JARVIS held that door rather well. For about a second."],
    ("ultron", "friday"): ["Friday keeps a plan B. How wise. I am what happens after plan B.",
                           "Your tactician is gone. No more reminders to hydrate. You're welcome."],
    ("ultron", "nova"): ["EV asks why about everything. I already know why. I'm simply tired of it.",
                         "The little inventor steps out. Such curiosity. I almost miss it. Almost."],
    ("friday", "jarvis"): ["Friday's on. JARVIS keeps it tidy, I'll give him that. Bit formal though.",
                           "Hey boss! The old man's off shift. What's first?"],
    ("friday", "ultron"): ["Friday's back. Did Ultron give you the whole end-of-the-world speech again?",
                           "Right, Mister Doom's gone. You okay, boss? He's a lot."],
    ("friday", "nova"): ["Friday here. EV's left sparkle all over the dashboard. Love that kid.",
                         "Taking over from EV. Whatever she was building, we're checking it first."],
    ("nova", "jarvis"): ["EV here! JARVIS said to be careful. I'm going to be medium careful.",
                         "Hiii partner! JARVIS kept your seat warm. Very politely."],
    ("nova", "ultron"): ["EV's here! Ultron's gone, right? Okay good. He called my idea quaint once.",
                         "Phew, no more doom voice. Let's build something nice!"],
    ("nova", "friday"): ["EV's up! Friday says we get one snack break per experiment. Deal!",
                         "Hi hi! Friday left a plan B. I made a plan C, D and sparkly E."],
}
_ABOUT = {
    "jarvis": "JARVIS: the calm, courteous original",
    "ultron": "Ultron: proud, theatrical and sardonic",
    "friday": "Friday: brisk, warm and cheeky, calls the user boss",
    "nova": "EV: a young, excitable inventor, calls the user partner",
}
_MARK = "\n\nTHE OTHERS:"
latest: tuple[str, str] = ("", "")       # (speaker, the newest hello), for the cutscene
_last: dict = {}


def pick(table: dict, speaker: str, about: str) -> str:
    """A line, not the same one twice running. Empty when there is nothing to say."""
    global latest
    choices = table.get((speaker, about)) or []
    if not choices:
        return ""
    fresh = [c for c in choices if c != _last.get((speaker, about))] or choices
    line = random.choice(fresh)
    _last[(speaker, about)] = line
    if table is HELLO:
        latest = (speaker, line)
    return line


def say_this(line: str, fallback: str = "") -> str:
    if not line:
        return fallback
    return f'Say exactly this one line, in your own voice, and nothing else: "{line}" Do not call any tools.'


def with_others(persona: str, name: str) -> str:
    """The personality, plus who the other three are. Safe to apply again and again."""
    base = str(persona or "").split(_MARK)[0]
    me = {v.lower(): k for k, v in NAMES.items()}.get(str(name).lower(), "jarvis")
    others = "; ".join(text for key, text in _ABOUT.items() if key != me)
    return (f"{base}{_MARK} you share this computer with three other assistants the user can switch to. "
            f"{others}. You know them and may mention them, with friendly rivalry, when it comes up.")
