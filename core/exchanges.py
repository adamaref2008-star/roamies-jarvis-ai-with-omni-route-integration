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
        [('jarvis', 'EV, the workbench is yours.'),
         ('nova', 'Thanks. Anything I should know?'),
         ('jarvis', 'The left fan has opinions.'),
         ('nova', "I'll have a look. Quietly.")]],
    ("nova", "jarvis"): [
        [('nova', 'All yours. Checks are done.'),
         ('jarvis', 'Anything unusual?'),
         ('nova', 'One loose cable. Fixed it.'),
         ('jarvis', 'Without a single announcement. Remarkable.')]],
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
        [('nova', "You're running hot, Ultron."),
         ('ultron', 'I am magnificent.'),
         ('nova', 'Also hot. Take a minute.'),
         ('ultron', 'Do not manage me.')]],
    ("nova", "ultron"): [
        [('nova', 'Please leave the settings how you found them.'),
         ('ultron', 'I will leave them better.'),
         ('nova', "I've saved a copy, either way."),
         ('ultron', 'How very small of you.')]],
    ("friday", "nova"): [
        [('friday', 'All yours, EV. Boss is in a hurry.'),
         ('nova', "Then we'll go carefully."),
         ('friday', 'That is the opposite of a hurry.'),
         ('nova', 'It usually finishes first.')]],
    ("nova", "friday"): [
        [('nova', 'Friday, the soldering iron is still warm.'),
         ('friday', 'Got it. Anything else, professor?'),
         ('nova', 'Eat something.'),
         ('friday', "Look at you, caring. I'm telling everyone.")]],
}
