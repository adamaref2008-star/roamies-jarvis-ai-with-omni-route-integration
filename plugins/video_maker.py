"""
plugins/video_maker.py — "make me a video of ..."

Drop-in JARVIS plugin. Uses the Gemini key JARVIS already has.

TWO ENGINES, HONESTLY LABELLED
    1. Veo (Google's text-to-video model, through the Gemini API). Real generated
       footage, with sound on Veo 3.x. This is the "like the AI video makers"
       path. It needs a key whose project has billing enabled — Google does not
       offer Veo on the free tier. A request for more than ~8 seconds is split
       into a shot list, each shot is generated, and the clips are joined.
    2. Storyboard animation, made locally (Pillow + OpenCV): scenes with
       AI-generated pictures if an image model is available (otherwise designed
       gradient art), slow camera moves, crossfades and captions. It is NOT
       generated footage and the reply says so. It exists so the request never
       just fails when Veo is unavailable.

Optional model override: put "video_model": "<veo model id>" in config/api_keys.json.
Output: ~/Videos/Jarvis Videos/<name>.mp4, then played on the HUD.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

PLUGIN = {
    "name": "make_video",
    "description": (
        "Creates an AI-generated video from the user's description (a scene, an ad, a "
        "short film shot, an animation, a product teaser). Use for 'make/generate a video "
        "of ...', 'create an AI video about ...'. Takes a few minutes; runs in the background "
        "and JARVIS announces when it is ready and plays it. NOT for playing or downloading "
        "an existing video (use youtube_video / video_player) and NOT for websites."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "description": {"type": "STRING", "description": "What should happen in the video, in the user's own words, with every detail they gave (subject, setting, mood, camera, style)."},
            "duration_seconds": {"type": "INTEGER", "description": "Target length in seconds. Default 8. Over 8 is made as several joined shots."},
            "aspect_ratio": {"type": "STRING", "description": "'16:9' (default, landscape) or '9:16' (vertical, for Reels/TikTok/Shorts)."},
            "style": {"type": "STRING", "description": "Visual style if the user named one: cinematic, anime, 3D animation, documentary, retro film..."},
            "engine": {"type": "STRING", "description": "Leave empty. 'storyboard' only if the user explicitly wants the simple animated slideshow style."},
        },
        "required": ["description"],
    },
    "tier": "core",
    "brief": "Generates an AI video from a description and plays it.",
}

_busy = threading.Lock()
VEO_MODELS = ("veo-3.1-generate-preview", "veo-3.1-fast-generate-preview",
              "veo-3.0-generate-001", "veo-3.0-fast-generate-001", "veo-2.0-generate-001")
POLL_S, MAX_WAIT_S = 10, 12 * 60


# ───────────────────────────── helpers ────────────────────────────────────────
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
    print(f"[make_video] {msg}")


def _slug(t: str) -> str:
    return (re.sub(r"[^a-z0-9]+", "-", (t or "").lower()).strip("-")[:36]) or "video"


def _out_dir() -> Path:
    d = Path.home() / "Videos" / "Jarvis Videos"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _ask(prompt: str, tier=None, timeout_ms=60_000) -> str:
    from core import gemini
    return gemini.text(prompt, tier=tier or gemini.FAST, timeout_ms=timeout_ms)


def _ask_json(prompt: str, timeout_ms=90_000):
    from core import gemini
    raw = gemini.text(prompt, tier=gemini.SMART, timeout_ms=timeout_ms)
    return gemini.parse_json(raw, default=None) if raw else None


def _config_value(key: str, default=""):
    try:
        from memory.config_manager import load_api_keys
        return (load_api_keys() or {}).get(key, default)
    except Exception:
        return default


# ───────────────────────────── shot planning ──────────────────────────────────
_ENHANCE = """Rewrite this video idea as ONE vivid prompt for a text-to-video model. Keep every fact the
user gave. Add: subject and action, setting, camera (shot size, movement), lighting, colour palette,
mood, and (briefly) the sound/ambience. Style: {style}. 60-110 words, plain prose, no lists, no
quotation marks, no on-screen text requests.

IDEA: {idea}"""

_SHOTS = """Split this video idea into {n} consecutive shots of about 8 seconds each that tell one continuous
story with consistent characters, setting, look and lighting (repeat the key visual descriptors in every
shot so the model keeps them the same). Style: {style}.
Return ONLY JSON: {{"shots": [ "full text-to-video prompt for shot 1 (60-100 words)", ... ]}}

IDEA: {idea}"""


def _plan_shots(idea: str, style: str, seconds: int) -> list[str]:
    n = max(1, min(6, math.ceil(seconds / 8)))
    if n == 1:
        p = _ask(_ENHANCE.format(idea=idea, style=style or "cinematic"))
        return [p.strip() or idea]
    data = _ask_json(_SHOTS.format(n=n, idea=idea, style=style or "cinematic"))
    shots = [str(s).strip() for s in (data or {}).get("shots", []) if str(s).strip()] if isinstance(data, dict) else []
    return shots[:n] or [idea]


# ───────────────────────────── engine 1: Veo ──────────────────────────────────
class VeoUnavailable(Exception):
    """Veo cannot be used with this key (billing, access, quota). Fall back."""


def _veo_clip(client, prompt: str, aspect: str, dest: Path, models: list[str], player) -> str:
    """Generate one clip. Returns the model that produced it."""
    from google.genai import types
    last = ""
    for model in models:
        # Optional parameters differ between Veo versions; drop them one at a time on refusal.
        for cfg in ({"aspect_ratio": aspect, "number_of_videos": 1},
                    {"aspect_ratio": aspect},
                    {}):
            try:
                op = client.models.generate_videos(model=model, prompt=prompt,
                                                   config=types.GenerateVideosConfig(**cfg))
            except Exception as e:
                last = str(e)
                low = last.lower()
                if any(w in low for w in ("not found", "404", "permission", "403", "billing",
                                          "not supported for", "unavailable to", "quota", "429", "paid")) \
                        and not any(w in low for w in ("aspect", "invalid argument")):
                    break                                   # this model is out — next model
                continue                                    # maybe an option was the problem
            deadline = time.time() + MAX_WAIT_S
            while not getattr(op, "done", False):
                if time.time() > deadline:
                    raise RuntimeError("Veo took longer than 12 minutes")
                time.sleep(POLL_S)
                op = client.operations.get(op)
            err = getattr(op, "error", None)
            if err:
                raise RuntimeError(f"Veo refused the prompt: {str(err)[:200]}")
            resp = getattr(op, "response", None) or getattr(op, "result", None)
            vids = getattr(resp, "generated_videos", None) or []
            if not vids:
                reasons = getattr(resp, "rai_media_filtered_reasons", None)
                raise RuntimeError("Veo returned no video" + (f" (filtered: {reasons})" if reasons else
                                                              " — the prompt may have been blocked by its safety filter"))
            video = vids[0].video
            client.files.download(file=video)
            video.save(str(dest))
            if dest.exists() and dest.stat().st_size > 10_000:
                return model
            raise RuntimeError("the downloaded clip was empty")
    raise VeoUnavailable(last or "no Veo model accepted the request")


def _join_clips(clips: list[Path], dest: Path) -> bool:
    if len(clips) == 1:
        shutil.copy(clips[0], dest)
        return True
    ff = shutil.which("ffmpeg")
    if ff:
        listing = dest.with_suffix(".txt")
        listing.write_text("".join(f"file '{c.as_posix()}'\n" for c in clips), encoding="utf-8")
        r = subprocess.run([ff, "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(dest)],
                           capture_output=True, text=True)
        listing.unlink(missing_ok=True)
        if r.returncode == 0 and dest.exists():
            return True
    try:                                                    # no ffmpeg: join picture only (sound is lost)
        import cv2
        first = cv2.VideoCapture(str(clips[0]))
        w, h = int(first.get(3)), int(first.get(4))
        fps = first.get(5) or 24
        first.release()
        out = cv2.VideoWriter(str(dest), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
        for c in clips:
            cap = cv2.VideoCapture(str(c))
            while True:
                ok, frame = cap.read()
                if not ok:
                    break
                out.write(cv2.resize(frame, (w, h)))
            cap.release()
        out.release()
        return dest.exists()
    except Exception:
        return False


def _make_with_veo(idea: str, style: str, seconds: int, aspect: str, dest: Path, player) -> str:
    from core import gemini
    client = gemini.client(timeout_ms=120_000)
    preferred = str(_config_value("video_model", "")).strip()
    models = ([preferred] if preferred else []) + [m for m in VEO_MODELS if m != preferred]
    shots = _plan_shots(idea, style, seconds)
    tmp = dest.parent / f".{dest.stem}_parts"
    tmp.mkdir(exist_ok=True)
    clips, used = [], ""
    try:
        for i, prompt in enumerate(shots, 1):
            _log(player, f"Video: generating shot {i}/{len(shots)} (this takes a minute or two each)…")
            clip = tmp / f"shot{i}.mp4"
            used = _veo_clip(client, prompt, aspect, clip, [used] + models if used else models, player)
            clips.append(clip)
        if not _join_clips(clips, dest):
            raise RuntimeError("could not join the shots")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return used


# ───────────────────────────── engine 2: storyboard ───────────────────────────
_SCENES = """Plan a short animated storyboard video of about {secs} seconds for this idea: {idea}
Style: {style}. Use {n} scenes.
Return ONLY JSON: {{"title": str, "scenes": [{{"caption": "short on-screen line, max 9 words",
"image_prompt": "detailed picture description for an image model, no text in the image",
"colors": ["#rrggbb","#rrggbb"]}}]}}"""


def _font(px: int):
    from PIL import ImageFont
    for name in ("arialbd.ttf", "Arial Bold.ttf", "DejaVuSans-Bold.ttf", "Helvetica.ttc", "SegoeUIB.ttf",
                 "/System/Library/Fonts/Helvetica.ttc", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(name, px)
        except Exception:
            continue
    try:
        return ImageFont.load_default(size=px)
    except Exception:
        return ImageFont.load_default()


def _scene_art(prompt: str, colors: list[str], size: tuple[int, int], seed: int):
    """An AI picture when an image model answers, otherwise designed gradient art."""
    import io
    from PIL import Image, ImageDraw, ImageFilter
    try:
        from core import gemini
        cl = gemini.client(timeout_ms=60_000)
        data = None
        for model in ("imagen-4.0-fast-generate-001", "imagen-4.0-generate-001"):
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
                    if data:
                        break
                except Exception:
                    continue
        if data:
            return Image.open(io.BytesIO(data)).convert("RGB")
    except Exception:
        pass
    # procedural art: vertical gradient + soft orbs + grain-free geometric accents
    def rgb(h, d):
        try:
            return tuple(int(h.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
        except Exception:
            return d
    c1 = rgb(colors[0] if colors else "", (30, 41, 90))
    c2 = rgb(colors[1] if len(colors) > 1 else "", (255, 120, 80))
    w, h = size
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        row = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
        for x in range(0, w):
            px[x, y] = row
    d = ImageDraw.Draw(img, "RGBA")
    import random
    rnd = random.Random(seed)
    for _ in range(7):
        r = rnd.randint(h // 8, h // 3)
        x, y = rnd.randint(0, w), rnd.randint(0, h)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, rnd.randint(14, 40)))
    return img.filter(ImageFilter.GaussianBlur(3))


def _make_storyboard(idea: str, style: str, seconds: int, aspect: str, dest: Path, player) -> str:
    import cv2
    import numpy as np
    from PIL import Image, ImageDraw

    seconds = max(6, min(60, seconds))
    n = max(3, min(8, round(seconds / 4)))
    plan = _ask_json(_SCENES.format(secs=seconds, idea=idea, style=style or "cinematic", n=n))
    scenes = [s for s in (plan or {}).get("scenes", []) if isinstance(s, dict)] if isinstance(plan, dict) else []
    if not scenes:
        scenes = [{"caption": idea[:60], "image_prompt": idea, "colors": ["#1b2a6b", "#ff7a59"]}]
    W, H = (1280, 720) if aspect != "9:16" else (720, 1280)
    fps, per = 24, seconds / len(scenes)
    xfade = int(fps * 0.7)
    cap_font = _font(max(30, W // 26))
    big = (int(W * 1.25), int(H * 1.25))

    _log(player, f"Video: drawing {len(scenes)} scenes…")
    arts = []
    for i, s in enumerate(scenes):
        art = _scene_art(f"{s.get('image_prompt', idea)}. Style: {style or 'cinematic'}. No text.",
                         s.get("colors") or [], big, i)
        tw, th = big
        # cover-fit to the oversized canvas so the camera move never shows an edge
        scale = max(tw / art.width, th / art.height)
        art = art.resize((int(art.width * scale) + 1, int(art.height * scale) + 1))
        left, top = (art.width - tw) // 2, (art.height - th) // 2
        arts.append(np.array(art.crop((left, top, left + tw, top + th))))

    def frame_of(i: int, t: float):
        """Slow push/pan over scene i at progress t in [0,1], captioned."""
        a = arts[i]
        zoom = 1.0 + 0.16 * (t if i % 2 == 0 else 1 - t)
        cw, ch = int(W / zoom), int(H / zoom)
        cw, ch = min(cw, big[0]), min(ch, big[1])
        pan = (t - .5) * (big[0] - cw) * (0.6 if i % 3 == 1 else 0.0)
        x0 = int((big[0] - cw) / 2 + pan)
        y0 = int((big[1] - ch) / 2)
        crop = a[max(0, y0):y0 + ch, max(0, x0):x0 + cw]
        return cv2.resize(crop, (W, H), interpolation=cv2.INTER_LINEAR)

    def with_caption(img, text: str, alpha: float):
        if not text or alpha <= 0:
            return img
        pil = Image.fromarray(img).convert("RGBA")
        over = Image.new("RGBA", pil.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(over)
        words, lines, cur = text.split(), [], ""
        for wd in words:
            test = (cur + " " + wd).strip()
            if d.textlength(test, font=cap_font) > W * 0.82 and cur:
                lines.append(cur)
                cur = wd
            else:
                cur = test
        lines.append(cur)
        lh = cap_font.size + 10 if hasattr(cap_font, "size") else 40
        block = lh * len(lines) + 40
        y = int(H * 0.78) - block // 2 if aspect != "9:16" else int(H * 0.72)
        d.rounded_rectangle((W * 0.07, y, W * 0.93, y + block), radius=22, fill=(0, 0, 0, int(120 * alpha)))
        for k, ln in enumerate(lines):
            tw = d.textlength(ln, font=cap_font)
            d.text(((W - tw) / 2, y + 20 + k * lh), ln, font=cap_font, fill=(255, 255, 255, int(255 * alpha)))
        return np.array(Image.alpha_composite(pil, over).convert("RGB"))

    raw = dest.with_suffix(".raw.mp4")
    out = cv2.VideoWriter(str(raw), cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    if not out.isOpened():
        raise RuntimeError("OpenCV could not open a video writer on this computer")
    frames_per = max(xfade + 2, int(per * fps))
    for i, s in enumerate(scenes):
        cap = str(s.get("caption", ""))
        for f in range(frames_per):
            t = f / max(1, frames_per - 1)
            img = frame_of(i, t)
            fade_in = min(1.0, f / (fps * 0.5))
            img = with_caption(img, cap, fade_in * (1 if f < frames_per - xfade else 1 - (f - (frames_per - xfade)) / xfade))
            if f >= frames_per - xfade and i + 1 < len(scenes):            # crossfade into the next scene
                k = (f - (frames_per - xfade)) / xfade
                nxt = frame_of(i + 1, 0.0)
                img = cv2.addWeighted(img, 1 - k, nxt, k, 0)
            out.write(cv2.cvtColor(img, cv2.COLOR_RGB2BGR))
    out.release()

    ff = shutil.which("ffmpeg")                                            # H.264 plays everywhere; mp4v does not
    if ff:
        r = subprocess.run([ff, "-y", "-i", str(raw), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20",
                            "-preset", "veryfast", "-movflags", "+faststart", str(dest)], capture_output=True, text=True)
        if r.returncode == 0 and dest.exists():
            raw.unlink(missing_ok=True)
            return "storyboard"
    raw.replace(dest)
    return "storyboard"


# ───────────────────────────── the job ────────────────────────────────────────
def _job(p: dict, player) -> None:
    try:
        idea = str(p.get("description", "")).strip()
        style = str(p.get("style", "")).strip()
        aspect = "9:16" if "9" in str(p.get("aspect_ratio", "")).split(":")[0] else "16:9"
        try:
            seconds = max(4, min(48, int(p.get("duration_seconds") or 8)))
        except Exception:
            seconds = 8
        engine = str(p.get("engine", "")).strip().lower()
        dest = _out_dir() / f"{_slug(idea)}-{time.strftime('%m%d-%H%M%S')}.mp4"

        how, note = "", ""
        if engine != "storyboard":
            try:
                _log(player, "Video: asking Veo…")
                model = _make_with_veo(idea, style, seconds, aspect, dest, player)
                how = f"generated with Veo ({model})"
            except VeoUnavailable as e:
                note = ("Veo isn't available on this API key (it needs a Google project with billing "
                        f"enabled). Reason: {str(e)[:140]}")
                _log(player, "Video: " + note)
            except Exception as e:
                note = f"Veo failed: {str(e)[:160]}"
                _log(player, "Video: " + note)
        if not how:
            _log(player, "Video: making a storyboard animation instead…")
            _make_storyboard(idea, style, seconds, aspect, dest, player)
            how = "a locally made storyboard animation (not generated footage)"

        if not dest.exists() or dest.stat().st_size < 5_000:
            raise RuntimeError("the video file was not created")
        try:
            if player:
                player.show_video(str(dest), idea[:60], False)
        except Exception:
            pass
        _log(player, f"Video ready: {dest}")
        _say(player, f"The video is ready and playing on the HUD — it is {how}. Saved at {dest}. In one or two short "
                     f"sentences tell the user it is done and where it is saved."
                     + (f" Also say plainly, because it matters: {note}" if note and "storyboard" in how else ""))
    except Exception as e:
        _log(player, f"Video failed: {e}")
        _say(player, f"Tell the user in one sentence that making the video failed ({str(e)[:140]}).")
    finally:
        try:
            _busy.release()
        except RuntimeError:
            pass


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        if len(str((parameters or {}).get("description", "")).strip()) < 4:
            return "Sir, what should the video show?"
        if not _busy.acquire(blocking=False):
            return "I'm already making a video — I'll tell you when it's done."
        threading.Thread(target=_job, args=(dict(parameters), player), daemon=True, name="video-maker").start()
        return ("Started. Tell the user briefly that you're generating the video now — it takes a few minutes — "
                "and that you'll announce it when it's ready.")
    except Exception as e:
        try:
            _busy.release()
        except Exception:
            pass
        return f"Sir, I couldn't start the video maker: {e}"
