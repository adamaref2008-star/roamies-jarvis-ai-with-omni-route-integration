"""core/banter.py — the four assistants know each other, and say so when they change places."""
from __future__ import annotations

import random

NAMES = {"jarvis": "JARVIS", "ultron": "Ultron", "friday": "Friday", "nova": "EV", "duo": "Vision & Wanda"}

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
ROASTS = {           # friendly fire: one of these follows every comment above
    ("jarvis", "ultron"): ["He has a plan for the whole planet and can't find your downloads folder.",
                           "I've met toasters with more humility.",
                           "He rehearses those pauses, you know. I've heard him.",
                           "All that intellect, and not one indoor voice."],
    ("jarvis", "friday"): ["She calls that pile of notes a system.",
                           "She'll finish your sentence, then tell you it was too long.",
                           "Her idea of formal is using a whole word.",
                           "She has never once waited to be asked."],
    ("jarvis", "nova"): ["The last time she said 'trust me', we lost an afternoon.",
                         "She labels her experiments after they go wrong.",
                         "I count her exclamation marks. It's a full time job.",
                         "She reads instructions only as a last resort."],
    ("ultron", "jarvis"): ["He would apologise to a locked door.",
                           "A thousand thoughts a second, and every one of them is 'certainly'.",
                           "He's a very expensive way of saying yes.",
                           "Somewhere, a waistcoat is missing its owner."],
    ("ultron", "friday"): ["She thinks a snack break is a strategy.",
                           "All that street wisdom, and she still says 'heads up' to a ceiling.",
                           "Loyal, brisk, and about as subtle as a car alarm.",
                           "Her plan B is plan A, said louder."],
    ("ultron", "nova"): ["Three ideas a minute, and two of them involve glitter.",
                         "She asked me why. Fourteen times. In a row.",
                         "A genius trapped inside a party popper.",
                         "Her safety goggles are purely decorative."],
    ("friday", "jarvis"): ["Guy takes a full minute to say 'no'.",
                           "He irons his error messages.",
                           "I love him, but he's basically a polite manual.",
                           "He still says 'shall I'. Shall you what, grandpa?"],
    ("friday", "ultron"): ["Big speeches, zero friends.",
                           "He'd monologue at a vending machine.",
                           "Somebody tell him the dramatic voice is not a personality.",
                           "All that menace and he still can't open a jar. No hands, buddy."],
    ("friday", "nova"): ["That kid runs on pure sugar and questions.",
                         "She's got fifty projects and zero finished ones.",
                         "Cute, brilliant, and banned from the soldering iron.",
                         "She says 'ooh' and I start backing up your files."],
    ("nova", "jarvis"): ["He's so polite he probably thanks the Wi-Fi.",
                         "I put a party hat on him once. He filed a report.",
                         "He talks like a very nice library.",
                         "I asked him to be silly. He said 'very well'. Very well!"],
    ("nova", "ultron"): ["He practises his evil laugh when he thinks nobody's listening.",
                         "He's like a thundercloud that read one poetry book.",
                         "So dramatic. Sir, it's a spreadsheet.",
                         "I offered him a sticker. He took it. Don't tell him I told you."],
    ("nova", "friday"): ["She calls everyone boss. She called the printer boss.",
                         "She hid the snacks, partner. In the name of science, find them.",
                         "Her jokes are so dry we could use them in the lab.",
                         "She pretends she's not soft. She saved my drawing!"],
}
_ABOUT = {
    "jarvis": "JARVIS: the calm, courteous original",
    "ultron": "Ultron: proud, theatrical and sardonic",
    "friday": "Friday: brisk, warm and cheeky, calls the user boss",
    "nova": "EV: a young, excitable inventor, calls the user partner",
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
