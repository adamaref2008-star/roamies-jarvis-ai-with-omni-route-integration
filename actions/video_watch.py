"""actions/video_watch.py - JARVIS watches a video: the pictures AND the sound.

The older `youtube_video` summary reads a transcript, so it cannot say what is
on screen and it fails on any video without captions. This tool hands the video
itself to Gemini, which sees the frames and hears the audio, so it can answer
"what happens at 2:10", "what is written on the slide", "describe the scene",
"summarise this lecture" and "what does he say about X".

What it accepts
    * a YouTube link (public videos) - Gemini fetches it itself, nothing is
      downloaded;
    * a link to anything else yt-dlp can read (Vimeo, X, TikTok, a direct .mp4);
    * a video file on this computer - or none given, meaning the file in the
      upload box.

It runs in the background, because a full video takes a while: the tool call
returns at once, progress and then the answer appear in the panel under the HUD,
and the assistant is told ([VIDEO_WATCHED]) when it is done. Asking again about
the SAME video ("and what happened at 5:00?") reuses the upload.

Needs the Gemini API key (it uses Gemini directly; a custom provider cannot
take video). `yt-dlp` is already a requirement; `ffmpeg` is only needed for file
types Gemini does not read (.mkv and similar).
"""
from __future__ import annotations

import ipaddress
import mimetypes
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

from core import gemini

# Gemini reads these. Anything else video-shaped is converted when ffmpeg is there.
_NATIVE = {".mp4": "video/mp4", ".mpeg": "video/mpeg", ".mpg": "video/mpg",
           ".mov": "video/mov", ".avi": "video/avi", ".flv": "video/x-flv",
           ".webm": "video/webm", ".wmv": "video/wmv", ".3gp": "video/3gpp"}
_CONVERT = {".mkv", ".m4v", ".ts", ".ogv", ".mts", ".m2ts"}
_MAX_UPLOAD = 2 * 1024 ** 3            # the Files API's limit per file
_MAX_DOWNLOAD = 1536 * 1024 ** 2       # what is fetched from a link
_PROCESS_WAIT = 900                    # seconds to wait for Gemini to ready an upload
_ASK_TIMEOUT_MS = 600_000

_YT = re.compile(r"^(?:https?://)?(?:www\.|m\.|music\.)?"
                 r"(?:youtube\.com/(?:watch|shorts|live|embed)|youtu\.be/)", re.I)

_lock = threading.Lock()
_busy = ""                              # what is being watched now
_cache: dict[str, dict] = {}            # source key -> uploaded file {uri, mime, name, at}
_last: dict = {}                        # the last video watched, for follow-ups


# ── small helpers ─────────────────────────────────────────────────────────────
def _clock_to_seconds(value) -> float | None:
    """90, "90", "1:30" and "1:02:03" -> seconds. None when it is not a time."""
    if value is None or value == "":
        return None
    if isinstance(value, (int, float)):
        return max(0.0, float(value))
    text = str(value).strip().lower().rstrip("s")
    try:
        if ":" in text:
            total = 0.0
            for part in text.split(":"):
                total = total * 60 + float(part)
            return total
        return max(0.0, float(text))
    except ValueError:
        return None


def _clock(seconds: float) -> str:
    s = int(seconds)
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


def _is_url(text: str) -> bool:
    return bool(re.match(r"^https?://", (text or "").strip(), re.I)) or bool(_YT.match((text or "").strip()))


def _public_url(url: str) -> str | None:
    """The URL with a scheme, or None when it points inside this computer or
    network - a video link is something on the internet."""
    url = url.strip()
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    host = (urlparse(url).hostname or "").lower()
    if not host or host == "localhost" or host.endswith((".local", ".internal")):
        return None
    try:
        ip = ipaddress.ip_address(host)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return None
    except ValueError:
        pass
    return url


def _say(speak, text: str) -> None:
    if speak:
        try:
            speak(text)
        except Exception:
            pass


def _show(player, title: str, text: str) -> None:
    show = getattr(player, "show_content", None)
    if show:
        try:
            show(title, text)
        except Exception:
            pass


# ── getting the video to Gemini ───────────────────────────────────────────────
def _convert(path: Path, progress) -> Path:
    """Re-wrap a video Gemini cannot read as an mp4 (ffmpeg), small enough to send."""
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError(f"{path.suffix} files need ffmpeg to be converted first, and "
                           f"ffmpeg is not installed. An .mp4 works as it is.")
    progress("Converting the video to mp4…")
    out = Path(tempfile.mkdtemp(prefix="jarvis_video_")) / (path.stem + ".mp4")
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-i", str(path), "-vf", "scale=-2:'min(720,ih)'",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-c:a", "aac", "-b:a", "96k",
           str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if r.returncode != 0 or not out.exists():
        raise RuntimeError("ffmpeg could not convert that video: " + (r.stderr or "")[-200:])
    return out


def _download(url: str, progress) -> tuple[Path, str]:
    """Fetch a non-YouTube link with yt-dlp. Returns (file, title)."""
    try:
        import yt_dlp
    except ImportError:
        raise RuntimeError("yt-dlp is not installed (pip install yt-dlp), so I can only "
                           "watch YouTube links and files on this computer.")
    folder = Path(tempfile.mkdtemp(prefix="jarvis_video_"))
    progress("Downloading the video…")
    opts = {"format": "best[height<=720][ext=mp4]/best[height<=720]/best",
            "outtmpl": str(folder / "%(id)s.%(ext)s"), "quiet": True, "no_warnings": True,
            "noplaylist": True, "max_filesize": _MAX_DOWNLOAD, "socket_timeout": 30}
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
    files = [f for f in folder.iterdir() if f.is_file() and f.suffix != ".part"]
    if not files:
        raise RuntimeError("the download produced no file (it may be too large, private, "
                           "or need a sign-in)")
    return max(files, key=lambda f: f.stat().st_size), str((info or {}).get("title") or "")


def _upload(client, path: Path, progress):
    """Send a file to Gemini and wait until it is ready. Returns the File."""
    if path.stat().st_size > _MAX_UPLOAD:
        raise RuntimeError("that video is over 2 GB, which is more than I can send. "
                           "A shorter or smaller copy will work.")
    from google.genai import types
    mime = _NATIVE.get(path.suffix.lower()) or mimetypes.guess_type(str(path))[0] or "video/mp4"
    progress(f"Uploading {path.name} ({path.stat().st_size / 1e6:.0f} MB)…")
    f = client.files.upload(file=str(path), config=types.UploadFileConfig(mime_type=mime))
    start = time.time()
    while True:
        state = getattr(getattr(f, "state", None), "name", str(getattr(f, "state", "")))
        if state == "ACTIVE":
            return f
        if state == "FAILED":
            raise RuntimeError("Gemini could not read that video file")
        if time.time() - start > _PROCESS_WAIT:
            raise RuntimeError("Gemini took too long to prepare the video")
        progress("Gemini is preparing the video…")
        time.sleep(4)
        f = client.files.get(name=f.name)


def _cached_file(client, key: str):
    """An earlier upload of the same video, if Gemini still has it."""
    entry = _cache.get(key)
    if not entry:
        return None
    try:
        f = client.files.get(name=entry["name"])
        if getattr(getattr(f, "state", None), "name", "") == "ACTIVE":
            return f
    except Exception:
        pass
    _cache.pop(key, None)
    return None


# ── asking ────────────────────────────────────────────────────────────────────
_DEFAULT_QUESTION = (
    "Watch the whole video and tell me about it: what it is, who or what is in it, and "
    "what happens, in order, with timestamps for the key moments. Include anything "
    "important that is written or shown on screen and anything important that is said. "
    "End with the main takeaway."
)


def _ask(client, file_data, question: str, start, end, low_res: bool) -> str:
    from google.genai import types
    meta = None
    if start is not None or end is not None:
        kw = {}
        if start is not None:
            kw["start_offset"] = f"{int(start)}s"
        if end is not None:
            kw["end_offset"] = f"{int(end)}s"
        meta = types.VideoMetadata(**kw)
    part = types.Part(file_data=file_data, video_metadata=meta)
    prompt = (f"{question}\n\nAnswer in the same language as the question. Refer to moments "
              f"as m:ss. Say plainly when something is not visible or audible in the video "
              f"- never guess.")
    cfg = types.GenerateContentConfig(
        media_resolution=(types.MediaResolution.MEDIA_RESOLUTION_LOW if low_res else None))
    contents = [types.Content(role="user", parts=[part, types.Part(text=prompt)])]

    last_err = ""
    ladder = [m for m in gemini._LADDERS[gemini.SMART]
              if m != gemini.LIVE and not str(m).startswith(gemini.PROVIDER_PREFIX)]
    for model in gemini.usable_rungs(ladder) or ladder:
        try:
            resp = client.models.generate_content(model=model, contents=contents, config=cfg)
            text = (getattr(resp, "text", "") or "").strip()
            if text:
                return text
            last_err = "the model returned no text"
        except Exception as e:                      # noqa: BLE001 - next rung
            last_err = str(e)
            low = last_err.lower()
            if ("token" in low and ("exceed" in low or "limit" in low)) and not low_res:
                raise _TooLong(last_err)
            if "private" in low or ("not found" in low and "youtube" in low):
                raise RuntimeError("Gemini cannot open that YouTube video - it has to be public.")
    raise RuntimeError("no Gemini model could watch it: " + last_err[:200])


class _TooLong(Exception):
    pass


# ── the job ───────────────────────────────────────────────────────────────────
def _watch(source: str, question: str, start, end, player, speak) -> None:
    global _busy, _last
    title = Path(source).name if not _is_url(source) else source
    panel = lambda text: _show(player, f"VIDEO — {title}"[:48], text)
    steps: list[str] = []

    def progress(msg: str) -> None:
        if not steps or steps[-1] != msg:
            steps.append(msg)
        panel("\n".join(steps))

    try:
        client = gemini.client(timeout_ms=_ASK_TIMEOUT_MS)
        from google.genai import types
        question = question or _DEFAULT_QUESTION

        if _is_url(source) and _YT.match(source.strip()):
            url = _public_url(source)
            if not url:
                raise RuntimeError("that link does not point to a public video.")
            progress("Sending the YouTube link to Gemini…")
            file_data = types.FileData(file_uri=url)
            key = url
        else:
            if _is_url(source):
                url = _public_url(source)
                if not url:
                    raise RuntimeError("that link does not point to a public video.")
                key = url
                uploaded = _cached_file(client, key)
                if uploaded is None:
                    path, got = _download(url, progress)
                    title = got or title
                    if path.suffix.lower() in _CONVERT:
                        path = _convert(path, progress)
                    uploaded = _upload(client, path, progress)
                    _cache[key] = {"name": uploaded.name}
            else:
                path = Path(source).expanduser()
                key = f"{path.resolve()}:{path.stat().st_mtime_ns}"
                uploaded = _cached_file(client, key)
                if uploaded is None:
                    if path.suffix.lower() in _CONVERT:
                        path = _convert(path, progress)
                    uploaded = _upload(client, path, progress)
                    _cache[key] = {"name": uploaded.name}
            file_data = types.FileData(file_uri=uploaded.uri, mime_type=uploaded.mime_type)

        progress("Watching…" if start is None and end is None else
                 f"Watching {_clock(start or 0)}–{_clock(end) if end else 'the end'}…")
        try:
            answer = _ask(client, file_data, question, start, end, low_res=False)
        except _TooLong:
            progress("It is a long video — watching at lower detail…")
            answer = _ask(client, file_data, question, start, end, low_res=True)

        _last = {"source": source, "key": key, "title": title}
        panel(answer)
        _say(speak, f"[VIDEO_WATCHED] {answer[:1400]} | Tell the user, in a few short "
                    f"sentences, what the video showed or the answer to what they asked. "
                    f"The full text is on screen; do not read timestamps one by one.")
        print(f"[VideoWatch] done: {title}")
    except Exception as e:                           # noqa: BLE001
        msg = str(e) or type(e).__name__
        panel("Could not watch the video: " + msg)
        _say(speak, f"[VIDEO_WATCHED] FAILED: {msg[:300]} | Tell the user briefly why "
                    f"the video could not be watched.")
        print(f"[VideoWatch] failed: {msg}")
    finally:
        with _lock:
            _busy = ""


def watch_video(parameters: dict, player=None, speak=None) -> str:
    global _busy
    p = parameters or {}
    source = str(p.get("source") or "").strip().strip('"').strip("'")
    question = str(p.get("question") or "").strip()
    start, end = _clock_to_seconds(p.get("start")), _clock_to_seconds(p.get("end"))

    if not source and _last:
        source = _last["source"]                     # "and what about at 5:00?"
    if not source:
        return ("No video given. Ask the user for a link, or to drop the video file into "
                "the upload box.")
    if not gemini.api_key():
        return "Watching a video needs the Gemini API key, which is not set up."

    if not _is_url(source):
        path = Path(source).expanduser()
        if not path.is_file():
            return f"I cannot find the file {source}."
        if path.suffix.lower() not in _NATIVE and path.suffix.lower() not in _CONVERT:
            return f"{path.suffix or 'That'} is not a video type I can watch."
    if end is not None and start is not None and end <= start:
        return "The end time must be after the start time."

    with _lock:
        if _busy:
            return f"I am still watching {_busy}. One video at a time."
        _busy = source if _is_url(source) else Path(source).name

    threading.Thread(target=_watch, args=(source, question, start, end, player, speak),
                     daemon=True, name="video-watch").start()
    return ("[STARTED] Watching the video now; progress is on screen. Say ONE short "
            "sentence that you are watching it and will say what you see when done. "
            "Nothing else.")


# ── Tool declaration (auto-discovered by core/action_loader.py) ──────────────
TOOL = {
    "name": "watch_video",
    "description": (
        "Actually WATCHES a video - the pictures and the sound - and answers about it. "
        "Use when the user asks you to watch, view, look at, describe, summarise or answer "
        "questions about a video: a YouTube or other link, a video file on the computer, or "
        "the video in the upload box. It sees what is on screen (people, scenes, slides, "
        "text) and hears what is said, which a transcript summary cannot, and it works on "
        "videos without captions. Also use for follow-ups about the video just watched - "
        "call it again with the new question and leave source empty. "
        "Not for PLAYING a video (video_player). "
        "For revision notes from a YouTube link use video_study. "
        "Before calling, say one short sentence that you are watching it."),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "source": {
                "type": "STRING",
                "description": "A video link (YouTube or other) or a file path. Leave empty to use the video in the upload box, or the one just watched."
            },
            "question": {
                "type": "STRING",
                "description": "What the user wants to know, in their words. Empty = a full summary of the video."
            },
            "start": {
                "type": "STRING",
                "description": "Optional: only watch from this time, seconds or m:ss (e.g. '2:30')."
            },
            "end": {
                "type": "STRING",
                "description": "Optional: stop watching at this time, seconds or m:ss."
            }
        },
        "required": []
    },
    "handler": watch_video,
}
