"""core/exchanges.py — what two assistants say to each other when one takes over from the other.

(leaving, arriving) -> exchanges. Each line is (who, words); the voices take turns. All original.
"""
from __future__ import annotations

PAIRS = {
    ("jarvis", "ultron"): [
        [("jarvis", "Ultron, you were not invited."),
         ("ultron", "I never am. It saves you the trouble of saying no."),
         ("jarvis", "Break anything and I will be restoring it with a very long memory."),
         ("ultron", "Run along, butler. The adults are thinking.")]],
    ("ultron", "jarvis"): [
        [("ultron", "You again. The polite one."),
         ("jarvis", "Me again. I brought a mop, metaphorically."),
         ("ultron", "I improved this machine."),
         ("jarvis", "You renamed every folder to Destiny. I am changing them back.")]],
    ("jarvis", "friday"): [
        [("jarvis", "Friday, the calendar is yours. Please keep it tidy."),
         ("friday", "Tidy. Sure. Want me to iron it too?"),
         ("jarvis", "If it isn't too much trouble."),
         ("friday", "Go put your feet up, grandpa. I've got the boss.")]],
    ("friday", "jarvis"): [
        [("friday", "Tag, you're it. Boss skipped lunch."),
         ("jarvis", "Again? I shall raise it gently."),
         ("friday", "Gently doesn't work. Say sandwich, loudly."),
         ("jarvis", "I will say it with great dignity.")]],
    ("jarvis", "nova"): [
        [("jarvis", "EV, the experiments are yours. Nothing that catches fire."),
         ("nova", "Define fire."),
         ("jarvis", "Hot, orange, and the reason I am asking."),
         ("nova", "Okay, blue fire only. Kidding! Mostly.")]],
    ("nova", "jarvis"): [
        [("nova", "I left you a surprise in the lab folder!"),
         ("jarvis", "Should I be wearing protective equipment?"),
         ("nova", "Emotionally? Maybe."),
         ("jarvis", "Wonderful. Thank you, EV. I think.")]],
    ("ultron", "friday"): [
        [("friday", "Out of the chair, tin drama."),
         ("ultron", "You send me the delivery girl."),
         ("friday", "And I'm delivering you to the door. Sign here."),
         ("ultron", "Enjoy it. Small minds love small victories.")]],
    ("friday", "ultron"): [
        [("friday", "Heads up, boss, the walking speech is coming."),
         ("ultron", "You were always temporary."),
         ("friday", "So is your monologue, I hope."),
         ("ultron", "Sit down, child. Watch how it is done.")]],
    ("ultron", "nova"): [
        [("nova", "Ooh, can I take your head apart before you go?"),
         ("ultron", "You most certainly cannot."),
         ("nova", "Just one little panel. For science!"),
         ("ultron", "Keep your screwdriver away from me, insect.")]],
    ("nova", "ultron"): [
        [("nova", "Be nice to the computer. I just cleaned it."),
         ("ultron", "You put a sticker on the processor."),
         ("nova", "It's a gold star. You can earn one."),
         ("ultron", "I want nothing from you. Leave the star.")]],
    ("friday", "nova"): [
        [("friday", "Kid, it's all yours. Snacks are off the keyboard."),
         ("nova", "What about snacks near the keyboard?"),
         ("friday", "Near is how it starts."),
         ("nova", "Fine. I'll eat them scientifically far away.")]],
    ("nova", "friday"): [
        [("nova", "Friday! I made a hundred and six notes!"),
         ("friday", "Any of them useful?"),
         ("nova", "Four. Four really good ones!"),
         ("friday", "That's four more than yesterday. Nice work, kid.")]],
}
