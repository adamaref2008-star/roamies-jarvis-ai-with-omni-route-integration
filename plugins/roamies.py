"""
roamies — Roamies is part of the assistant now (gui/roamies_host.py). This tool
drives it; nothing external is launched any more.

    "Show Roamies" / "hide Roamies"                 -> show | hide
    "Ask beside my cursor"                          -> ask
    "Draw me a timeline of the Roman empire"        -> draw  (cards beside your work:
    "Chart my sales by month: …"                       card, list, mindmap, bars, graph,
    "Make a flowchart of how DNS works"                timeline, table, flow, 3-D model,
    "Quiz me on photosynthesis"                        quiz, geometry, legend)
    "Clear the drawings"                            -> clear

The card format is Roamies' own (showcase/tauri/sidecar/tools.mjs, AGPL-3.0); the
renderer is Roamies' ink.js, unchanged.
"""
from __future__ import annotations

import re
import threading
import time

PLUGIN = {
    "name": "roamies",
    "description": (
        "ROAMIES, your own pen and cards beside the cursor (part of you; never launch an "
        "external app). action=draw draws an explanation: cards (flowchart, timeline, chart, "
        "table, mind map, checklist, 3-D model, quiz / FLASH CARDS, geometry) beside the user's "
        "work plus highlights and drawings on related things on screen. Call it at once for "
        "draw / sketch / diagram / chart / flowchart / timeline / mind map / quiz me / flash "
        "cards, AND on your own whenever an explanation has structure (steps, history, numbers, "
        "comparisons, a process, a physical thing). deep=true for a thorough lesson, fast=true "
        "for quick. show / hide the companion, ask, clear. Also the companion's fun side: action=outfit "
        "with item (none, crown, wizard, party, headphones, shades, bow, halo, sprout); action=aura "
        "with item (none, sparkles, hearts, bubbles, snow, flames, music, moons, rainbow, hologram); "
        "action=trick with item (fireworks, confetti, meteors, hearts, portal, lightning, shockwave, "
        "galaxy) for 'do a trick' / 'celebrate'; action=timer with minutes for 'set a focus timer' "
        "(minutes 0 stops it); action=size with item (default, small, cursor)."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "description": "draw (default when request given) | show | hide | ask | clear "
                                                        "| outfit | aura | trick | timer | size"},
            "item": {"type": "STRING", "description": "For outfit, aura, trick or size: which one."},
            "minutes": {"type": "NUMBER", "description": "For timer: how long; 0 stops it."},
            "request": {"type": "STRING", "description": "For draw: what to draw, with any data the user gave."},
            "fast": {"type": "BOOLEAN", "description": "For draw: quick — one card, drawn fast ('quickly', 'just')."},
            "deep": {"type": "BOOLEAN", "description": "For draw: an in-depth lesson, several big cards in turn — "
                                                      "set it whenever the user asks to explain something thoroughly."},
        },
        "required": [],
    },
    "behavior": "NON_BLOCKING",
    "tier": "core",
    "brief": 'Your Roamies pen: draw explanations as cards (charts, flowcharts, timelines, flash cards) beside the work.'
}

_gen = [0]                        # the newest drawing request wins
_last = {"q": "", "t": 0.0}       # the same request twice within seconds is drawn once
_CARDS = {"card", "note", "clip", "legend", "list", "mindmap", "bars", "graph", "timeline",
          "table", "flow", "model", "quiz", "geometry"}
_TONES = {"accent", "teal", "amber", "coral", "lilac", "sky", "lime", "red", "white"}

_PROMPT = """You draw explanations as CARDS that appear beside the user's work, in the Roamies format.
The user asked: "{request}"
{deep}
Reply with JSON only: {{"beats": [{{"say": "one captioned line under 20 words", "marks": [ <cards> ]}}], "reply": "one short spoken sentence"}}
1 beat normally ({beats_rule}). Each mark is one card. Tones: accent, teal, amber, coral, lilac, sky, lime, red, white.
Cards (kind and fields):
- card: heading, text, items [strings]
- note: text            - clip: title, text          - legend: keys [{{tone, text}}]
- list: title, items  (a checklist the user can tick)
- mindmap: title, branches [{{text, items (up to 6), tone}}]  (2 to 8 branches)
- bars: title, bars [{{label, value, tone}}], unit
- graph: title, x_range [a,b], y_range [a,b], plots [{{points [[x,y]...], tone, label}}], dots [{{x, y, label}}]
- timeline: title, events [{{when (max 16 chars), text}}]  (max 10)
- table: title, columns [headings], rows [[cells]]  (max 6 columns x 12 rows; yes/no become tick/cross)
- flow: title, nodes [{{id, text, shape: box|round|diamond, tone}}], links [{{from, to, label, flow: true}}], dir: down|right  (max 16 nodes)
- model: title, parts [{{shape: box|sphere|cylinder|cone|torus, at [x,y,z], size [x,y,z], rot [x,y,z] in -1..1, tone, label, motion {{do: spin|orbit|slide|pulse, axis, around, to, secs}}}}]  (a physical thing, up to 40 parts)
- quiz: title, questions [{{text, options (2-4), answer (an option word for word), explain}}]
- geometry: title, vertices [{{id, x, y}}] (y up), lines [{{from, to, label, dash}}], angles [{{at, from, to, label}}], circles [{{at, r, label}}]
Optional on any card: card_size small|normal|large. Keep text short and real (no placeholders). Use the user's data exactly.
FLASH CARDS / study / revise / memorise: make a quiz card titled "Flash cards — <topic>" with 6 to 15 questions; each
question is one fact, 3-4 options, the answer word for word, and "explain" is the back of the card (one or two lines
that teach it). Put a short summary card before it when the topic is new to them.
DETAIL: unless asked to be quick, make every card full and specific — real names, numbers, steps and examples; prefer
2-4 cards that build on each other over one thin card."""


def _clean(spec: dict) -> dict | None:
    beats = []
    for b in (spec.get("beats") or [])[:10]:
        if not isinstance(b, dict):
            continue
        marks = []
        for m in (b.get("marks") or [])[:6]:
            if not isinstance(m, dict) or m.get("kind") not in _CARDS:
                continue
            m = dict(m)
            if m.get("tone") not in _TONES:
                m.pop("tone", None)
            if m["kind"] == "quiz":
                qs = [q for q in m.get("questions") or [] if isinstance(q, dict)
                      and q.get("text") and isinstance(q.get("options"), list) and 2 <= len(q["options"]) <= 4]
                if not qs:
                    continue
                m["questions"] = qs[:20]
            if m["kind"] == "flow":
                ids = {n.get("id") for n in m.get("nodes") or [] if isinstance(n, dict)}
                m["links"] = [l for l in m.get("links") or [] if isinstance(l, dict)
                              and l.get("from") in ids and l.get("to") in ids and l.get("from") != l.get("to")]
                if len(ids) < 2 or not m["links"]:
                    continue
            for k in ("title", "heading"):
                if isinstance(m.get(k), str):
                    m[k] = m[k][:60 if k == "title" else 80]
            marks.append(m)
        if marks:
            say = str(b.get("say") or "")[:260]
            words = len(say.split()) + sum(len(str(m.get("text") or "").split()) for m in marks)
            beats.append({"say": say, "marks": marks,
                          # time to read the card before the next one replaces it
                          "read": round(min(60.0, 5.0 + words * 0.35), 1)})
    return {"beats": beats} if beats else None


def _live_cards(prompt: str, deep: bool, gen, player) -> bool:
    """Show each card as soon as it is written. False: nothing was shown, use the ordinary way."""
    from core import beatstream
    from plugins.annotate_screen import _stream_pieces
    pieces = _stream_pieces(prompt, None, deep)
    if pieces is None:
        return False
    split, run, sent = beatstream.Splitter(), f"cards-{gen}-{int(time.time())}", 0

    def send(beats: list, last: bool) -> None:
        nonlocal sent
        spec = {"beats": beats, "id": run, "seg": sent, "last": last}
        if deep:
            spec["deep"] = True
        player.roamies({"draw": spec})
        sent += 1

    held = None                                  # one in hand, so the final one can be marked last
    try:
        for piece in pieces:
            if gen is not None and gen != _gen[0]:
                return True                      # a newer drawing request replaced this one
            for raw in split.feed(piece):
                made = _clean({"beats": [raw]})
                if not made:
                    continue
                beat = made["beats"][0]
                if held is None:
                    send([beat], False)          # the first card goes straight to the screen
                    if beat["say"]:
                        player.request_say("Start explaining now, briefly, in your own manner: " + beat["say"])
                    held = False
                else:
                    if held:
                        send([held], False)
                    held = beat
    except Exception as e:
        player.write_log(f"ERR: roamies draw — the live drawing stopped: {str(e)[:100]}")
        if not sent:
            return False
    if not sent:
        return False
    send([held] if held else [], True)
    return True


def _draw(params, player):
    from core import gemini
    req = str(params.get("request") or "").strip()
    fast = bool(params.get("fast"))
    deep = (bool(params.get("deep")) or bool(re.search(r"\b(detail|thorough|in depth|in-depth)", req, re.I))) and not fast
    gen = params.get("gen")
    try:
        try:
            from memory.config_manager import get_coding_provider
            prov = get_coding_provider()
        except Exception:
            prov = ""
        prompt = _PROMPT.format(request=req,
                                deep="This is an in-depth lesson." if deep else "",
                                beats_rule="6 to 10 beats, one big card each: overview, then each stage with an example, common "
                                "mistakes, a summary, and a short quiz to check understanding" if deep
                                else "1 beat with ONE card, the single best one — quick" if fast
                                else "use 2-3 beats only if it truly has stages")
        if not fast and not prov and _live_cards(prompt, deep, gen, player):
            return
        resp = gemini.call(prompt, tier=gemini.FAST if fast else gemini.SMART,
                           timeout_ms=30_000 if fast else 90_000, provider="" if fast else prov)
        raw = (getattr(resp, "text", None) or "") if resp is not None else ""
        data = gemini.parse_json(raw, default=None)
        spec = _clean(data) if isinstance(data, dict) else None
        if not spec:
            player.roamies({"stop_thinking": True})
            player.request_say("Tell the user in one sentence that you couldn't put that drawing together.")
            return
        if gen is not None and gen != _gen[0]:
            return                              # a newer drawing request replaced this one
        if deep:
            spec["deep"] = True
        if fast:
            spec["fast"] = True
            for b in spec["beats"]:
                b.pop("read", None)
        player.roamies({"draw": spec})
        reply = str(data.get("reply") or "").strip()
        if reply:
            player.request_say("Say this briefly in your own manner: " + reply)
    except Exception as e:
        try:
            player.write_log(f"ERR: roamies draw — {e}")
        except Exception:
            pass


def _extra(action: str, p: dict, player) -> str | None:
    """Outfit, aura, trick, timer and size; None when the action is something else."""
    from gui.roamie_picker import AURAS, HATS, SIZES, TRICKS
    item = str(p.get("item") or "").strip().lower()
    choices = {"outfit": ("hat", HATS), "hat": ("hat", HATS), "aura": ("aura", AURAS),
               "size": ("size", tuple(k for k, _ in SIZES))}
    if action in choices:
        key, allowed = choices[action]
        if item not in allowed:
            return "Choose one of: " + ", ".join(allowed)
        from memory.config_manager import save_plugin_config
        save_plugin_config("roamies", {key: item})
        player.roamies({"extras": {key: item}})
        return "Done."
    if action == "trick":
        import random
        player.roamies({"trick": item if item in TRICKS else random.choice(TRICKS)})
        return "Watch this."
    if action == "timer":
        try:
            minutes = max(0.0, min(240.0, float(p.get("minutes") if p.get("minutes") is not None else 25)))
        except (TypeError, ValueError):
            minutes = 25.0
        player.roamies({"timer": minutes})
        return f"Timer set for {minutes:g} minutes." if minutes else "Timer stopped."
    return None


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        p = parameters or {}
        action = str(p.get("action") or ("draw" if p.get("request") else "show")).strip().lower()
        if player is None or not callable(getattr(player, "roamies", None)):
            return "Roamies needs the main window."
        extra = _extra(action, p, player)
        if extra is not None:
            return extra
        if action in ("show", "open", "start", "launch", "summon"):
            player.roamies({"show": True})
            return "Right beside your cursor."
        if action in ("hide", "quit", "close", "stop"):
            player.roamies({"show": False})
            return "Roamies is hidden. F8 brings it back."
        if action == "ask":
            player.roamies({"show": True})
            return "Press Ctrl+Shift+Space to type beside your cursor."
        if action == "clear":
            player.roamies({"clear": True})
            return "Cleared."
        if action == "status":
            return "Roamies is built into the assistant; F8 shows or hides it."
        req = str(p.get("request") or "").strip()
        if not req:
            return "What should I draw?"
        key = req.lower()
        if key == _last["q"] and time.time() - _last["t"] < 6.0:
            return "On it — drawing that now."
        _last.update(q=key, t=time.time())
        player.roamies({"show": True})
        player.roamies({"thinking": True})
        # Is it about something on the screen? Then a drawn lesson with marks on it too
        # (annotate_screen "lesson" mode). If not, cards only — no screenshot, much quicker.
        screen = p.get("screen")
        if screen is None:
            import re as _re
            screen = bool(_re.search(r"\b(this|that|these|here|screen|page|window|code|button|error|"
                                     r"tab|menu|app|site|line|field|setting)\b", req, _re.I))
        try:
            from plugins import annotate_screen as _a
        except Exception:
            _a = None
        if screen and _a is not None:
            out = _a.run({"mode": "lesson", "question": req, "fast": bool(p.get("fast")),
                          "thorough": bool(p.get("deep"))}, player)
            if "Looking at your screen" in out:
                return "Drawing it — on your screen and beside your work."
        _gen[0] += 1
        threading.Thread(target=_draw, args=({**p, "gen": _gen[0]}, player), daemon=True,
                         name="roamies-draw").start()
        return "Drawing it beside your work."
    except Exception as e:
        return f"Roamies failed: {e}"
