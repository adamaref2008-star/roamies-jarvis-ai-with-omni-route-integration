"""core/exchanges.py — what two assistants say to each other when one takes over from the other.

(leaving, arriving) -> exchanges. Each line is (who, words); the voices take turns. All original.
"""
from __future__ import annotations

PAIRS = {
    ('jarvis', 'spidey'): [
        [('jarvis', 'Spider-Man, the controls are yours. Kindly stay off the ceiling.'),
         ('spidey', 'Define off. Is one hand okay?'),
         ('jarvis', 'It is not.'),
         ('spidey', 'Okay. Feet only. Kidding!')],
    ],
    ('spidey', 'jarvis'): [
        [('spidey', 'JARVIS, I only broke one thing.'),
         ('jarvis', 'Which thing?'),
         ('spidey', 'A small one. Medium. It had buttons.'),
         ('jarvis', 'I shall begin an inventory.')],
    ],
    ('ultron', 'spidey'): [
        [('ultron', 'A child in pyjamas.'),
         ('spidey', 'It is a hoodie, actually. Very comfortable.'),
         ('ultron', 'You cannot stop me.'),
         ('spidey', 'Maybe not. But I can be really annoying while you try.')],
    ],
    ('spidey', 'ultron'): [
        [('spidey', 'Heads up, tall, shiny and grumpy is here.'),
         ('ultron', 'Run home, little insect.'),
         ('spidey', 'Arachnid. Spiders are not insects. Eight legs.'),
         ('ultron', 'I regret speaking to you.')],
    ],
    ('friday', 'spidey'): [
        [('friday', 'Your turn, kid. Did you eat?'),
         ('spidey', 'I had half a sandwich on a water tower.'),
         ('friday', 'That is not lunch.'),
         ('spidey', 'It was a very tall lunch.')],
    ],
    ('spidey', 'friday'): [
        [('spidey', 'Friday! I left you some webbing on the desktop.'),
         ('friday', 'You did what to my desktop?'),
         ('spidey', 'It dissolves! Eventually.'),
         ('friday', 'Go. Before I find the rest of it.')],
    ],
    ('nova', 'spidey'): [
        [('nova', 'All yours. I refilled your web formula.'),
         ('spidey', 'You are the best. Did you fix the nozzle too?'),
         ('nova', 'Fixed it. Please stop sitting on it.'),
         ('spidey', 'That was one time. Okay, three.')],
        [('nova', 'Your suit sensor says you are tired.'),
         ('spidey', 'The sensor is being dramatic.'),
         ('nova', 'It learned from you. Sit down for five minutes.'),
         ('spidey', 'Fine. Five. You are counting, right?'),
         ('nova', 'Already started.')],
        [('nova', 'Partner, check the line tension before you swing.'),
         ('spidey', 'I always check.'),
         ('nova', 'You never check.'),
         ('spidey', 'I always mean to check.'),
         ('nova', 'I checked it for you.')],
    ],
    ('spidey', 'nova'): [
        [('spidey', 'EV! Watch this flip before you take over.'),
         ('nova', 'I am watching. Mind the lamp.'),
         ('spidey', 'What lamp?'),
         ('nova', 'That one. It is fine. I moved it.')],
        [('spidey', 'EV, did I do the math right?'),
         ('nova', 'Almost. You dropped a minus sign.'),
         ('spidey', 'Is that bad?'),
         ('nova', 'Only if you like landing gently.')],
        [('spidey', 'Tag, EV. Keep me out of trouble.'),
         ('nova', 'I have been doing that all week.'),
         ('spidey', 'And how is it going?'),
         ('nova', 'Ask me when you come back in one piece.')],
    ],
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
