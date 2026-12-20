"""
plugins/website_builder.py — "build me a website for ..."

Drop-in JARVIS plugin. Needs plugins/_site_assets.py beside it.

HOW IT GETS GOOD RESULTS (instead of one long prompt and hope)
    1. PLAN    One model call decides the brand, palette, fonts, page list and the
               sections of every page. Nothing is written yet, so the design is
               coherent across pages.
    2. WRITE   Each page is its own model call, written against a fixed, tested
               design system (plugins/_site_assets.py). Pages run in parallel.
               A second call writes `custom.css` — the art direction that makes
               this site look different from the last one.
    3. CHECK   Plain-code lint (placeholder text, dead links, missing alt text,
               thin pages) — a thin page is rewritten once.
    4. LOOK    If Playwright is installed (browser_control already needs it) the
               site is screenshotted at desktop and phone size and a vision model
               critiques it. A CSS-only patch is applied if it scores low, and is
               rolled back if it makes the phone layout overflow.
    5. SHOW    Saved to  ~/Documents/Jarvis Sites/<name>/  and opened.

run() returns at once; the build happens on a worker thread and JARVIS speaks up
when it is done (player.request_say), as AGENTS.md requires.
"""
from __future__ import annotations

import html as _html
import json
import re
import threading
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

try:                                   # the helper must sit beside this file
    from plugins._site_assets import APP_JS, BASE_CSS, VOCABULARY
except Exception:                      # loader imports by path; fall back to it
    import importlib.util as _u
    _p = Path(__file__).with_name("_site_assets.py")
    _s = _u.spec_from_file_location("_site_assets", _p)
    _m = _u.module_from_spec(_s)
    _s.loader.exec_module(_m)          # type: ignore[union-attr]
    APP_JS, BASE_CSS, VOCABULARY = _m.APP_JS, _m.BASE_CSS, _m.VOCABULARY

PLUGIN = {
    "name": "build_website",
    "description": (
        "Designs and builds a complete, detailed, multi-section website (real copy, "
        "responsive layout, animations, several pages if useful) from a description, "
        "saves it to the Documents folder and opens it. Use for 'make me a website / "
        "landing page / portfolio / store page / site for my ...'. Takes a few minutes; "
        "it runs in the background and JARVIS announces when it is ready. NOT for "
        "editing a site that already exists (use dev_agent) and NOT for videos "
        "(use make_video)."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "description": {"type": "STRING", "description":
                "What the site is for, who it is for, and anything specific the user wants "
                "on it. Pass the user's own words plus any details they gave."},
            "brand_name": {"type": "STRING", "description": "Name of the business / person / project, if given."},
            "style": {"type": "STRING", "description":
                "Look and feel if the user said one: 'dark and neon', 'minimal editorial', "
                "'playful and colourful', 'luxury'. Leave empty to let the designer decide."},
            "pages": {"type": "STRING", "description":
                "Comma-separated page names if the user asked for specific ones "
                "(e.g. 'home, menu, about, contact'). Leave empty to let the designer decide."},
            "language": {"type": "STRING", "description": "Language of the site's text. Default: the language the user spoke."},
            "ai_images": {"type": "BOOLEAN", "description":
                "Generate a few pictures with the image model (default true; skipped quietly if unavailable)."},
        },
        "required": ["description"],
    },
    "tier": "core",
    "brief": "Builds a complete multi-page website from a description and opens it.",
}

_busy = threading.Lock()
_FONT_RE = re.compile(r"^[A-Za-z0-9 ]{2,40}$")
_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_WORDS = re.compile(r"[A-Za-zÀ-ɏЀ-ӿ؀-ۿ぀-ヿ一-鿿']+")


# ───────────────────────────── small helpers ──────────────────────────────────
def _slug(text: str, default: str = "site") -> str:
    s = re.sub(r"[^a-z0-9]+", "-", (text or "").lower()).strip("-")
    return (s[:40] or default)


def _say(player, instruction: str) -> None:
    try:
        if player and getattr(player, "request_say", None):
            player.request_say(instruction)
    except Exception:
        pass


def _log(player, msg: str) -> None:
    try:
        if player:
            player.write_log(msg)
    except Exception:
        pass
    print(f"[website_builder] {msg}")


def _luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _on(hex_color: str) -> str:
    """Readable text colour for a background."""
    lum = _luminance(hex_color)
    dark_ratio = (lum + 0.05) / (_luminance("#0b0b0f") + 0.05)
    white_ratio = 1.05 / (lum + 0.05)
    return "#0b0b0f" if dark_ratio >= white_ratio else "#ffffff"


def _mix(a: str, b: str, t: float) -> str:
    ar, ag, ab = (int(a[i:i + 2], 16) for i in (1, 3, 5))
    br, bg, bb = (int(b[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % (round(ar + (br - ar) * t), round(ag + (bg - ag) * t), round(ab + (bb - ab) * t))


def _hex(value, default: str) -> str:
    v = str(value or "").strip()
    return v if _HEX_RE.match(v) else default


def _text_of(response) -> str:
    return (getattr(response, "text", None) or "").strip() if response is not None else ""


def _ask(prompt, tier=None, timeout_ms=120_000, images=None) -> str:
    """One model call through core.gemini (deadline + fallback ladder)."""
    from core import gemini
    tier = tier or gemini.SMART
    if images:
        resp = gemini.call([prompt, *images], tier=tier, timeout_ms=timeout_ms, vision=True)
        return _text_of(resp)
    # The coding service (e.g. OmniRoute's coding combo) writes the site when
    # the user chose one; the rest of the ladder stays behind it.
    try:
        from memory.config_manager import get_coding_provider
        prov = get_coding_provider()
    except Exception:
        prov = ""
    return _text_of(gemini.call(prompt, tier=tier, timeout_ms=timeout_ms, provider=prov))


def _ask_json(prompt, tier=None, timeout_ms=120_000, images=None):
    from core import gemini
    raw = _ask(prompt, tier, timeout_ms, images)
    return gemini.parse_json(raw, default=None) if raw else None


# ───────────────────────────── 1. planning ────────────────────────────────────
_PLAN_PROMPT = """You are a senior brand designer and art director planning a complete website.

BRIEF: {brief}
BRAND NAME: {name}
REQUESTED LOOK: {style}
REQUESTED PAGES: {pages}
SITE LANGUAGE: {language}

Decide everything BEFORE any HTML is written. Be specific and opinionated — avoid the
generic "blue SaaS template" look unless the brief truly calls for it. Pick a point of
view (editorial, brutalist, warm-craft, luxe, playful, technical, retro, organic...) that
suits the audience, and carry it through palette, type and copy voice.

Return ONLY JSON of this shape:
{{
 "brand": {{"name": str, "tagline": str, "voice": "2 sentences on how the copy should sound",
            "audience": str, "primary_goal": "the one action visitors should take"}},
 "design": {{"mood": "3-5 words", "motif": "one recurring visual idea",
   "palette": {{"bg":"#rrggbb","surface":"#rrggbb","text":"#rrggbb","muted":"#rrggbb","accent":"#rrggbb","accent2":"#rrggbb"}},
   "fonts": {{"display":"a Google Font","body":"a Google Font"}},
   "radius_px": 6-28 }},
 "pages": [ {{"file":"index.html","nav":"Home","title":str,"purpose":str,
   "sections":[ {{"type":"hero|features|story|stats|steps|gallery|testimonials|pricing|faq|team|timeline|menu|contact|cta|logos|comparison|content","heading":str,"content_notes":"concrete facts, items, numbers, names to include"}} ]}} ]
}}

RULES
- {page_rule}
- The first page is index.html. Other file names are lowercase-with-dashes ending in .html.
- Every page has 5-9 sections (index has 7-10). Hero first, a call to action near the end.
- Palette: text on bg and on surface must have strong contrast (WCAG AA). Muted text still readable.
  Dark designs are welcome when they fit. accent must stand out from bg.
- Fonts must be real Google Fonts that pair well (e.g. display: "Fraunces", "Space Grotesk",
  "Playfair Display", "Syne", "DM Serif Display", "Bricolage Grotesque", "Outfit"; body: "Inter",
  "DM Sans", "Manrope", "Work Sans", "Source Sans 3").
- content_notes must contain invented-but-plausible CONCRETE specifics appropriate to the brief
  (product names, prices, hours, places, numbers, team roles). No lorem ipsum, no "[Your text here]".
"""


def _fallback_plan(brief: str, name: str, page_names: list[str]) -> dict:
    name = name or "Your Brand"
    files = [("index.html", "Home")]
    for p in page_names:
        if p.lower() not in ("home", "index"):
            files.append((_slug(p, "page") + ".html", p.title()))
    pages = []
    for f, nav in files:
        secs = ([{"type": "hero", "heading": name, "content_notes": brief}] if f == "index.html" else
                [{"type": "hero", "heading": nav, "content_notes": brief}])
        secs += [{"type": t, "heading": h, "content_notes": brief} for t, h in
                 (("features", "What we do"), ("story", "Our story"), ("stats", "In numbers"),
                  ("steps", "How it works"), ("testimonials", "What people say"),
                  ("faq", "Questions"), ("cta", "Let's get started"))]
        pages.append({"file": f, "nav": nav, "title": f"{nav} — {name}", "purpose": brief, "sections": secs})
    return {"brand": {"name": name, "tagline": brief[:90], "voice": "Warm, clear and confident.",
                      "audience": "Visitors", "primary_goal": "Get in touch"},
            "design": {"mood": "clean modern confident", "motif": "soft gradients",
                       "palette": {}, "fonts": {}, "radius_px": 16},
            "pages": pages}


def _normalise_plan(raw, brief: str, name: str, page_names: list[str]) -> dict:
    plan = raw if isinstance(raw, dict) else _fallback_plan(brief, name, page_names)
    if not isinstance(plan.get("pages"), list) or not plan["pages"]:
        plan = _fallback_plan(brief, name, page_names)
    brand = plan.setdefault("brand", {})
    brand["name"] = str(brand.get("name") or name or "Your Brand")[:60]
    brand.setdefault("tagline", brief[:90])
    brand.setdefault("voice", "Warm, clear and confident.")
    design = plan.setdefault("design", {})
    pal = design.get("palette") if isinstance(design.get("palette"), dict) else {}
    bg = _hex(pal.get("bg"), "#fafaf7")
    dark = _luminance(bg) < 0.25
    text = _hex(pal.get("text"), "#f3f3f5" if dark else "#15151a")
    # Safety net: if the model picked unreadable text, override it.
    if abs(_luminance(bg) - _luminance(text)) < 0.35:
        text = "#f3f3f5" if dark else "#15151a"
    accent = _hex(pal.get("accent"), "#5b5bf0")
    design["palette"] = {
        "bg": bg, "text": text, "accent": accent,
        "accent2": _hex(pal.get("accent2"), _mix(accent, "#ff7a59" if not dark else "#22d3ee", 0.55)),
        "surface": _hex(pal.get("surface"), _mix(bg, "#ffffff" if dark else "#ffffff", 0.06 if dark else 0.7)),
        "muted": _hex(pal.get("muted"), _mix(text, bg, 0.38)),
    }
    if abs(_luminance(design["palette"]["muted"]) - _luminance(bg)) < 0.22:   # unreadable muted text
        design["palette"]["muted"] = _mix(text, bg, 0.3)
    fonts = design.get("fonts") if isinstance(design.get("fonts"), dict) else {}
    disp = str(fonts.get("display") or "").strip()
    body = str(fonts.get("body") or "").strip()
    design["fonts"] = {"display": disp if _FONT_RE.match(disp) else "Space Grotesk",
                       "body": body if _FONT_RE.match(body) else "Inter"}
    try:
        design["radius_px"] = max(4, min(32, int(design.get("radius_px", 16))))
    except Exception:
        design["radius_px"] = 16

    seen, pages = set(), []
    for i, p in enumerate(plan["pages"][:7]):
        if not isinstance(p, dict):
            continue
        f = "index.html" if i == 0 else (_slug(str(p.get("file", "")).replace(".html", ""), f"page{i}") + ".html")
        if f in seen:
            f = f"page{i}.html"
        seen.add(f)
        secs = [s for s in (p.get("sections") or []) if isinstance(s, dict)][:11]
        if not secs:
            secs = [{"type": "hero", "heading": str(p.get("title", "")), "content_notes": brief}]
        pages.append({"file": f, "nav": str(p.get("nav") or Path(f).stem.title())[:24],
                      "title": str(p.get("title") or brand["name"])[:90],
                      "purpose": str(p.get("purpose") or ""), "sections": secs})
    plan["pages"] = pages
    return plan


# ───────────────────────────── 2. writing ─────────────────────────────────────
def _font_link(design: dict) -> str:
    fams = []
    for key in ("display", "body"):
        f = design["fonts"][key]
        if f not in [x[0] for x in fams]:
            fams.append((f, "wght@400;500;600;700;800" if key == "body" else "wght@500;600;700;800"))
    q = "&".join("family=" + n.replace(" ", "+") + ":" + w for n, w in fams)
    return f"https://fonts.googleapis.com/css2?{q}&display=swap"


def _tokens(design: dict) -> str:
    p = design["palette"]
    soft = _mix(p["bg"], p["text"], 0.05)
    line = "color-mix(in srgb, var(--text) 13%, transparent)"
    return (":root{"
            f"--bg:{p['bg']};--surface:{p['surface']};--text:{p['text']};--muted:{p['muted']};"
            f"--accent:{p['accent']};--accent-2:{p['accent2']};--on-accent:{_on(p['accent'])};"
            f"--soft:{soft};--line:{line};--radius:{design['radius_px']}px;--maxw:1180px;"
            f"--font-display:'{design['fonts']['display']}',system-ui,sans-serif;"
            f"--font-body:'{design['fonts']['body']}',system-ui,sans-serif;"
            "}\n")


def _header(plan: dict, current: str) -> str:
    brand = _html.escape(plan["brand"]["name"])
    mark = _html.escape(plan["brand"]["name"].strip()[:1].upper() or "•")
    cur_attr = ' aria-current="page"'
    cta_page = next((p for p in plan["pages"][1:] if re.search(r"contact|book|order|reserv|join|shop|pricing", p["file"] + p["nav"], re.I)), None)
    items = "".join(
        '<li><a href="%s"%s>%s</a></li>' % (p["file"], cur_attr if p["file"] == current else "", _html.escape(p["nav"]))
        for p in plan["pages"] if not (cta_page and p is cta_page and p["file"] != current))
    cta = (f'<li class="nav__cta"><a class="btn btn--primary" href="{cta_page["file"]}">{_html.escape(cta_page["nav"])}</a></li>'
           if cta_page and cta_page["file"] != current else "")
    return (f'<a class="skip" href="#main">Skip to content</a>'
            f'<header class="site-header"><div class="container nav">'
            f'<a class="brand" href="index.html"><span class="brand__mark" aria-hidden="true">{mark}</span>{brand}</a>'
            f'<button class="nav-toggle" aria-label="Menu" aria-expanded="false" aria-controls="nav-links"><span></span><span></span><span></span></button>'
            f'<ul class="nav__links" id="nav-links">{items}{cta}</ul></div></header>')


def _footer(plan: dict) -> str:
    brand = _html.escape(plan["brand"]["name"])
    tag = _html.escape(plan["brand"].get("tagline", ""))
    links = "".join(f'<li><a href="{p["file"]}">{_html.escape(p["nav"])}</a></li>' for p in plan["pages"])
    return (f'<footer class="site-footer"><div class="container"><div class="footer__grid">'
            f'<div><a class="brand" href="index.html"><span class="brand__mark" aria-hidden="true">{brand[:1]}</span>{brand}</a>'
            f'<p class="muted" style="max-width:34ch;margin-top:1rem">{tag}</p></div>'
            f'<div><h4>Explore</h4><ul>{links}</ul></div>'
            f'<div><h4>Say hello</h4><ul><li><a href="#top">Back to top ↑</a></li></ul></div></div>'
            f'<div class="footer__base"><span>© <span data-year>2026</span> {brand}. All rights reserved.</span>'
            f'<span>Made with care.</span></div></div></footer>')


_PAGE_PROMPT = """You are writing the <main> content of ONE page of a website. Output ONLY the inner HTML
of <main> — no <html>, <head>, <body>, <header>, <footer>, no markdown fences, no commentary.

SITE
  Brand: {brand} — {tagline}
  Voice: {voice}
  Audience: {audience}     Primary goal: {goal}
  Mood: {mood}     Recurring motif: {motif}
  Language of all visible text: {language}

THIS PAGE: {file}  ("{title}")  — {purpose}
SECTIONS, in order:
{sections}

OTHER PAGES you may link to (use these exact file names, never invent others): {links}
IMAGES YOU MAY USE (already on disk, relative paths): {images}

DESIGN SYSTEM — build only from these ready-made classes (the CSS exists already):
{vocab}
Wrap each section as <section class="section ..." id="..."><div class="container"> ... </div></section>.
Add class "reveal" to cards, headings blocks and media so they animate in; stagger with reveal-delay-1..3.
Alternate plain / .section--alt backgrounds; use .section--accent or .cta-band once for emphasis.

QUALITY BAR — this is what separates a great site from a template:
- REAL, specific copy written for this brand. Concrete details, numbers, names, prices, places, hours,
  benefits. Never lorem ipsum, never "Feature one", never bracketed placeholders.
- Strong headlines (a promise or a point of view, not "Welcome to our website").
- Visuals without stock photos: use inline <svg> (icons 24x24 stroke="currentColor" fill="none" stroke-width="1.8",
  abstract illustrations, charts, simple product/UI mock-ups with .mock) — or the IMAGES listed above.
  Every <img> needs a meaningful alt. Decorative svg gets aria-hidden="true".
- Each section: a clear heading hierarchy (one <h1> on the page only, in the hero), scannable structure,
  and at least 2 distinct layouts across the page (grid, split, steps, stats, timeline...).
- Hero: headline + .lead + two .hero__actions buttons + a .hero__visual (mock, svg or image) + a .badge-row.
- Buttons/links must point to real targets: other pages above, or #section-ids that exist on this page.
- Contact/booking sections use <form class="form" data-demo> with a .form__ok message element.
- At least {min_words} words of visible text on this page. Detailed and complete, not a skeleton.
"""


def _sections_text(page: dict) -> str:
    out = []
    for i, s in enumerate(page["sections"], 1):
        out.append(f'  {i}. [{s.get("type", "content")}] "{s.get("heading", "")}" — {s.get("content_notes", "")}')
    return "\n".join(out)


def _clean_main(text: str) -> str:
    t = (text or "").strip()
    m = re.search(r"```(?:html)?\s*(.*?)```", t, re.S | re.I)
    if m:
        t = m.group(1).strip()
    m = re.search(r"<main[^>]*>(.*)</main>", t, re.S | re.I)
    if m:
        t = m.group(1)
    t = re.sub(r"(?is)<\s*/?\s*(html|head|body|header|footer)[^>]*>", "", t)
    t = re.sub(r"(?is)<script\b.*?</script>", "", t)                     # behaviour is ours, not the model's
    t = re.sub(r"(?i)\son(?:click|load|error|mouse\w+|focus|submit)\s*=\s*(\"[^\"]*\"|'[^']*')", "", t)
    t = re.sub(r"(?is)<link\b[^>]*>", "", t)
    return t.strip()


def _visible_words(fragment: str) -> int:
    t = re.sub(r"(?is)<(script|style|svg)\b.*?</\1>", " ", fragment)
    t = re.sub(r"<[^>]+>", " ", t)
    return len(_WORDS.findall(_html.unescape(t)))


def _write_page(plan: dict, page: dict, language: str, images: list[str], expand_note: str = "") -> str:
    brand, design = plan["brand"], plan["design"]
    n = len(page["sections"])
    min_words = 450 if page["file"] == "index.html" else 280
    prompt = _PAGE_PROMPT.format(
        brand=brand["name"], tagline=brand.get("tagline", ""), voice=brand.get("voice", ""),
        audience=brand.get("audience", ""), goal=brand.get("primary_goal", ""),
        mood=design.get("mood", ""), motif=design.get("motif", ""), language=language,
        file=page["file"], title=page["title"], purpose=page["purpose"],
        sections=_sections_text(page), links=", ".join(p["file"] for p in plan["pages"]),
        images=", ".join(images) if images else "none — use inline SVG only",
        vocab=VOCABULARY, min_words=min_words)
    if expand_note:
        prompt += "\n\nPREVIOUS ATTEMPT PROBLEM: " + expand_note
    body = _clean_main(_ask(prompt, timeout_ms=180_000))
    if _visible_words(body) < min_words * 0.6 and not expand_note:
        # too thin — one rewrite that says so
        again = _clean_main(_ask(prompt + "\n\nPREVIOUS ATTEMPT PROBLEM: it was too short and generic. "
                                 f"Write every one of the {n} sections in full with concrete detail.",
                                 timeout_ms=180_000))
        if _visible_words(again) > _visible_words(body):
            body = again
    return body


_CSS_PROMPT = """Write `custom.css`: the ART DIRECTION layer for a website that already has a working
design system. Output ONLY CSS, no fences.

Brand: {brand}. Mood: {mood}. Motif: {motif}. Voice: {voice}
Existing CSS variables you can use: --bg --surface --text --muted --accent --accent-2 --on-accent --soft --line --radius --font-display --font-body
Existing classes: {vocab}

Goal: make this site look unmistakably designed for THIS brand, not like a template.
Do things like: a distinctive hero treatment (.hero, .hero__visual), a signature background texture or
shape for .section--alt (CSS gradients, conic/radial patterns, noise via SVG data-URI), a custom heading
detail (underline swoosh, highlight, outline text) via .hero h1 span / .eyebrow, characterful buttons,
unusual card corners/borders, a motif repeated as ::before/::after decoration, hover micro-interactions.
Rules: 60-160 lines; only override or add — never remove layout; no @import, no external url(); keep text
contrast high; do not change font sizes drastically; must not cause horizontal scrolling on phones;
respect prefers-reduced-motion for animations.
"""


def _write_custom_css(plan: dict) -> str:
    css = _ask(_CSS_PROMPT.format(brand=plan["brand"]["name"], mood=plan["design"].get("mood", ""),
                                  motif=plan["design"].get("motif", ""), voice=plan["brand"].get("voice", ""),
                                  vocab=VOCABULARY), timeout_ms=120_000)
    return _safe_css(css)


def _safe_css(css: str, limit: int = 12_000) -> str:
    css = re.sub(r"```(?:css)?", "", css or "").strip()
    css = re.sub(r"(?i)@import[^;]*;", "", css)
    css = re.sub(r"(?i)url\(\s*['\"]?(?!data:image/svg)[^)]*\)", "none", css)   # no remote assets
    css = re.sub(r"(?i)</?style[^>]*>", "", css)
    css = re.sub(r"(?i)expression\s*\(|javascript:|behavior\s*:", "", css)
    if css.count("{") != css.count("}"):
        return ""                                   # unbalanced → drop it rather than break the page
    return css[:limit]


# ───────────────────────────── images (optional) ──────────────────────────────
def _generate_images(plan: dict, out: Path, player) -> list[str]:
    """Up to three pictures. Every failure is silent: the site works without them."""
    made: list[str] = []
    try:
        from core import gemini
        cl = gemini.client(timeout_ms=60_000)
    except Exception:
        return made
    mood, brand = plan["design"].get("mood", ""), plan["brand"]["name"]
    ideas = [("hero.jpg", f"Hero image for the website of {brand}: {plan['brand'].get('tagline', '')}. "
                          f"Mood: {mood}. Cinematic, editorial photography, no text, no logos, 16:9."),
             ("feature.jpg", f"Detail / lifestyle photo for {brand}. Mood: {mood}. Natural light, no text, 4:3."),
             ("story.jpg", f"Atmospheric supporting image for {brand}'s story section. Mood: {mood}. No text, 4:3.")]
    (out / "assets").mkdir(exist_ok=True)
    for fname, prompt in ideas:
        data = None
        for model in ("imagen-4.0-generate-001", "imagen-4.0-fast-generate-001"):
            try:
                r = cl.models.generate_images(model=model, prompt=prompt)
                data = r.generated_images[0].image.image_bytes
                break
            except Exception:
                continue
        if data is None:
            for model in ("gemini-2.5-flash-image", "gemini-2.5-flash-image-preview"):
                try:
                    r = cl.models.generate_content(model=model, contents=prompt)
                    for part in r.candidates[0].content.parts:
                        inline = getattr(part, "inline_data", None)
                        if inline and inline.data:
                            data = inline.data
                            break
                    if data:
                        break
                except Exception:
                    continue
        if not data:
            break                                   # no image model on this key — stop trying
        (out / "assets" / fname).write_bytes(data)
        made.append(f"assets/{fname}")
        _log(player, f"image ready: {fname}")
    return made


# ───────────────────────────── 3. assembling & checking ───────────────────────
def _assemble(plan: dict, page: dict, body: str, lang: str) -> str:
    desc = _html.escape(page["purpose"] or plan["brand"].get("tagline", ""))[:155]
    return (f'<!doctype html>\n<html lang="{_html.escape(lang)}">\n<head>\n<meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'<title>{_html.escape(page["title"])}</title>\n<meta name="description" content="{desc}">\n'
            f'<meta name="theme-color" content="{plan["design"]["palette"]["bg"]}">\n'
            f'<link rel="preconnect" href="https://fonts.googleapis.com">\n'
            f'<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
            f'<link rel="stylesheet" href="{_font_link(plan["design"])}">\n'
            f'<link rel="stylesheet" href="assets/styles.css">\n<link rel="stylesheet" href="assets/custom.css">\n'
            f'</head>\n<body id="top">\n{_header(plan, page["file"])}\n<main id="main">\n{body}\n</main>\n'
            f'{_footer(plan)}\n<script src="assets/app.js" defer></script>\n</body>\n</html>\n')


def _fix_links(body: str, valid_files: set[str]) -> str:
    def repl(m):
        target = m.group(2)
        base = target.split("#")[0]
        if base.endswith(".html") and base not in valid_files:
            return f'{m.group(1)}"index.html{("#" + target.split("#", 1)[1]) if "#" in target else ""}"'
        return m.group(0)
    return re.sub(r'(href=)"([^"]+)"', repl, body)


def _lint(pages: dict[str, str], plan: dict) -> list[str]:
    issues = []
    for f, body in pages.items():
        if re.search(r"lorem ipsum|\[(your|insert|company|brand)[^\]]*\]|feature (one|two|three)\b|placeholder", body, re.I):
            issues.append(f"{f}: placeholder text")
        if re.search(r"<img(?![^>]*\balt=)", body, re.I):
            issues.append(f"{f}: <img> without alt")
        if len(re.findall(r"<h1\b", body, re.I)) != 1:
            issues.append(f"{f}: needs exactly one <h1>")
        ids = set(re.findall(r'\bid="([^"]+)"', body))
        for a in set(re.findall(r'href="#([^"]+)"', body)):
            if a not in ids and a != "top":
                issues.append(f"{f}: link to missing #{a}")
    return issues


def _repair_anchors(body: str) -> str:
    ids = set(re.findall(r'\bid="([^"]+)"', body))
    return re.sub(r'href="#([^"]+)"', lambda m: m.group(0) if (m.group(1) in ids or m.group(1) == "top") else 'href="#top"', body)


# ───────────────────────────── 4. looking at it ───────────────────────────────
_CRITIQUE = """You are a ruthless art director reviewing screenshots of a website that was just built.
Screenshot 1 is the desktop top of the page, 2 is further down the desktop page, 3 is the phone view.
Brand: {brand}. Intended mood: {mood}.

Judge only what you can SEE: contrast/legibility, empty or broken areas, overlapping or cut-off
text, awkward spacing, weak hierarchy, an unfinished look, phone layout problems.
Return ONLY JSON: {{"score": 1-10, "problems": [short strings], "css_patch": "CSS that fixes the
worst problems using existing classes, or empty string"}}. Be honest: 8+ means genuinely good."""


def _screenshots(out: Path, plan: dict, player):
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        return None
    shots = []
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch()
            try:
                url = (out / "index.html").resolve().as_uri()
                desk = browser.new_page(viewport={"width": 1440, "height": 900})
                desk.goto(url, wait_until="load", timeout=30_000)
                desk.evaluate("document.querySelectorAll('.reveal').forEach(e=>e.classList.add('in'))")
                desk.wait_for_timeout(1200)
                shots.append(desk.screenshot(type="jpeg", quality=70))
                desk.evaluate("window.scrollTo(0, 1500)")
                desk.wait_for_timeout(400)
                shots.append(desk.screenshot(type="jpeg", quality=70))
                overflow_desktop = desk.evaluate("document.documentElement.scrollWidth > innerWidth + 2")
                phone = browser.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=1)
                phone.goto(url, wait_until="load", timeout=30_000)
                phone.evaluate("document.querySelectorAll('.reveal').forEach(e=>e.classList.add('in'))")
                phone.wait_for_timeout(900)
                shots.append(phone.screenshot(type="jpeg", quality=70))
                overflow_phone = phone.evaluate("document.documentElement.scrollWidth > innerWidth + 2")
                return shots, bool(overflow_desktop or overflow_phone)
            finally:
                browser.close()
    except Exception as e:
        _log(player, f"screenshot check skipped: {e}")
        return None


def _visual_pass(out: Path, plan: dict, player) -> str:
    first = _screenshots(out, plan, player)
    if not first:
        return "visual check skipped"
    shots, overflow = first
    try:
        import io
        import PIL.Image
        images = [PIL.Image.open(io.BytesIO(b)) for b in shots]
    except Exception:
        return "visual check skipped"
    verdict = _ask_json(_CRITIQUE.format(brand=plan["brand"]["name"], mood=plan["design"].get("mood", "")),
                        images=images, timeout_ms=90_000)
    score = 0
    if isinstance(verdict, dict):
        try:
            score = int(verdict.get("score", 0))
        except Exception:
            score = 0
    patch = _safe_css(str((verdict or {}).get("css_patch", "")), 4000) if isinstance(verdict, dict) else ""
    note = f"self-review {score}/10" if score else "self-review unavailable"
    css_file = out / "assets" / "custom.css"
    if overflow and not patch:
        patch = "html,body{overflow-x:hidden}img,svg,video,iframe,table{max-width:100%}"
    if patch and (score <= 7 or overflow):
        before = css_file.read_text(encoding="utf-8")
        css_file.write_text(before + "\n/* review patch */\n" + patch + "\n", encoding="utf-8")
        again = _screenshots(out, plan, player)
        if again and again[1] and not overflow:          # the patch introduced overflow
            css_file.write_text(before, encoding="utf-8")
            note += ", patch rolled back"
        else:
            note += ", polish applied"
    return note


# ───────────────────────────── the job ────────────────────────────────────────
def _build(params: dict, player) -> None:
    started = time.time()
    brief = str(params.get("description", "")).strip()
    name = str(params.get("brand_name", "")).strip()
    style = str(params.get("style", "")).strip() or "designer's choice"
    page_names = [p.strip() for p in re.split(r"[,\n;]+", str(params.get("pages", ""))) if p.strip()][:6]
    language = str(params.get("language", "")).strip() or "the same language as the brief"
    want_images = params.get("ai_images", True) is not False

    try:
        _log(player, "Website: planning the design…")
        plan_prompt = _PLAN_PROMPT.format(
            brief=brief, name=name or "(invent a fitting one)", style=style,
            pages=", ".join(page_names) or "(you decide: 1 page for simple briefs, 3-5 for businesses)",
            language=language,
            page_rule=("Use exactly these pages, in this order: " + ", ".join(page_names)) if page_names
            else "Choose the page set that best serves the brief (usually 1 long page, or 3-5 pages for a business).")
        plan = _normalise_plan(_ask_json(plan_prompt, timeout_ms=150_000), brief, name, page_names)
        if page_names and plan["pages"][0]["file"] != "index.html":
            plan["pages"][0]["file"] = "index.html"

        folder = Path.home() / "Documents" / "Jarvis Sites" / f"{_slug(plan['brand']['name'])}-{time.strftime('%m%d-%H%M')}"
        (folder / "assets").mkdir(parents=True, exist_ok=True)
        (folder / "assets" / "styles.css").write_text(_tokens(plan["design"]) + BASE_CSS, encoding="utf-8")
        (folder / "assets" / "app.js").write_text(APP_JS, encoding="utf-8")
        (folder / "assets" / "custom.css").write_text("", encoding="utf-8")
        (folder / "plan.json").write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")

        # The Studio panel shows every file as it is written, then the live page.
        from core import studio
        studio.begin(player, f"Website — {plan['brand']['name']}", kind="web", folder=str(folder))
        studio.plan({**{p["file"]: "page" for p in plan["pages"]},
                     "assets/styles.css": "design system", "assets/custom.css": "art direction",
                     "assets/app.js": "interactions"})
        studio.file("assets/styles.css", (folder / "assets" / "styles.css").read_text(encoding="utf-8"),
                    "css", "done", folder / "assets" / "styles.css")
        studio.file("assets/app.js", APP_JS, "javascript", "done", folder / "assets" / "app.js")
        studio.note("Plan ready: " + ", ".join(p["file"] for p in plan["pages"]))

        lang_code = "en"
        images: list[str] = []
        with ThreadPoolExecutor(max_workers=4) as pool:
            css_f = pool.submit(_write_custom_css, plan)
            img_f = pool.submit(_generate_images, plan, folder, player) if want_images else None
            if img_f is not None:
                try:
                    images = img_f.result(timeout=200)
                except Exception:
                    images = []
            _log(player, f"Website: writing {len(plan['pages'])} page(s)…")
            for p in plan["pages"]:
                studio.state(p["file"], "writing")
            futs = {p["file"]: pool.submit(_write_page, plan, p, language, images) for p in plan["pages"]}
            bodies = {}
            for f, fu in futs.items():
                bodies[f] = fu.result()
                pg = next(p for p in plan["pages"] if p["file"] == f)
                studio.file(f, _assemble(plan, pg, bodies[f], "en"), "html", "writing", folder / f)
                studio.note(f"Wrote {f}")
            try:
                css = css_f.result(timeout=180)
                (folder / "assets" / "custom.css").write_text(css, encoding="utf-8")
                studio.file("assets/custom.css", css, "css", "done", folder / "assets" / "custom.css")
            except Exception:
                pass

        valid = {p["file"] for p in plan["pages"]}
        blank = [f for f, b in bodies.items() if _visible_words(b) < 60]
        if blank and len(blank) == len(bodies):
            _say(player, "Tell the user, in one short sentence, that the website could not be written because "
                         "the language model did not answer — suggest checking the API key or quota and trying again.")
            return
        for f in blank:                                   # a page that failed outright gets a graceful stub
            bodies[f] = ('<section class="section"><div class="container center"><h1>Coming soon</h1>'
                         '<p class="lead">This page is being written.</p></div></section>')
        for f in bodies:
            bodies[f] = _repair_anchors(_fix_links(bodies[f], valid))

        issues = _lint(bodies, plan)
        for p in plan["pages"]:
            html_out = _assemble(plan, p, bodies[p["file"]], lang_code)
            (folder / p["file"]).write_text(html_out, encoding="utf-8")
            studio.file(p["file"], html_out, "html", "done", folder / p["file"])
        studio.note("Reviewing the layout at desktop and phone size…")

        _log(player, "Website: reviewing the result…")
        review = _visual_pass(folder, plan, player)

        mins = max(1, round((time.time() - started) / 60))
        summary = (f"{plan['brand']['name']}: {len(plan['pages'])} page(s), "
                   f"{sum(_visible_words(b) for b in bodies.values())} words, "
                   f"{len(images)} AI image(s). Review: {review}."
                   + (f" Lint notes: {'; '.join(issues[:4])}." if issues else ""))
        try:
            if player:
                player.show_content(f"Website — {plan['brand']['name']}",
                                    f"{summary}\n\nSaved to:\n{folder}\n\nPages: "
                                    + ", ".join(p["file"] for p in plan["pages"]))
        except Exception:
            pass
        studio.finish("done", summary)
        _log(player, f"Website ready ({mins} min): {folder}")
        try:
            webbrowser.open((folder / "index.html").resolve().as_uri())
        except Exception:
            pass
        _say(player, f"The website for {plan['brand']['name']} is finished and open in the browser. In one or two "
                     f"short sentences tell the user it is ready, it has {len(plan['pages'])} page(s), and it is saved "
                     f"in their Documents folder under Jarvis Sites. Mention it only if true: {review}.")
    except Exception as e:                                # never let the worker die silently
        try:
            from core import studio
            studio.finish("failed", str(e)[:200])
        except Exception:
            pass
        _log(player, f"Website build failed: {e}")
        _say(player, f"Tell the user in one sentence that building the website failed ({str(e)[:120]}).")
    finally:
        try:
            _busy.release()
        except RuntimeError:
            pass


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        brief = str((parameters or {}).get("description", "")).strip()
        if len(brief) < 8:
            return "Sir, what should the website be about? Tell me who it is for and what it should show."
        if not _busy.acquire(blocking=False):
            return "I'm already building a website — I'll tell you when it's done."
        threading.Thread(target=_build, args=(dict(parameters), player), daemon=True, name="website-builder").start()
        return ("Started. I'm designing and writing the website now — a detailed one takes a few minutes. "
                "Tell the user briefly that it's underway and that you'll announce when it is ready.")
    except Exception as e:
        try:
            _busy.release()
        except Exception:
            pass
        return f"Sir, I couldn't start the website builder: {e}"
