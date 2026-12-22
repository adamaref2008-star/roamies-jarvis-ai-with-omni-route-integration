"""'What's this?' for something circled on screen or held up to the camera."""
import threading
from pathlib import Path

PLUGIN = {
    "name": "look_closer",
    "description": (
        "Identify and explain ONE thing the user picks out. source=camera when they hold an object "
        "up: 'what is this', 'what am I holding', 'look at this thing' — shows a photo with its "
        "parts labelled. source=screen when they want to circle a part of the screen to ask about "
        "('let me circle it', 'what's this bit'): they drag a box. Don't use it for explaining the "
        "whole screen (annotate_screen)."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "source": {"type": "STRING", "description": "camera | screen"},
            "question": {"type": "STRING", "description": "What they want to know."},
        },
        "required": ["source"],
    },
    "behavior": "NON_BLOCKING",
    "tier": "core",
    "brief": "Identify a thing held to the camera or circled on screen, with labels.",
}

OUT = Path(__file__).resolve().parent.parent / "memory" / "insights" / "look.jpg"

_ASK = """The user is holding something up to their webcam and asks: "{question}"
Find the main object they are showing (not the person or the room). Reply with JSON only:
{{"name": "what it is", "say": "1-3 short sentences answering them",
 "parts": [{{"box": [x, y, w, h], "label": "max 6 words"}}]}}
Boxes are in 0-1000 units of the picture: the object first, then up to 4 notable parts.
Do not identify people. If you are not sure what it is, say so."""


def label(jpeg: bytes, parts: list, out: Path) -> Path:
    """Draw the numbered boxes on the photo."""
    import io

    from PIL import Image, ImageDraw
    img = Image.open(io.BytesIO(jpeg)).convert("RGB")
    d = ImageDraw.Draw(img)
    colours = ("#38d8ff", "#ffd23f", "#7ee787", "#ff7ab6", "#b794ff")
    for i, part in enumerate(parts[:5]):
        try:
            x, y, w, h = (float(v) for v in part["box"])
        except Exception:
            continue
        x0, y0 = max(0, x * img.width / 1000), max(0, y * img.height / 1000)
        x1, y1 = min(img.width - 1, (x + w) * img.width / 1000), min(img.height - 1, (y + h) * img.height / 1000)
        if x1 <= x0 or y1 <= y0:
            continue
        colour = colours[i % len(colours)]
        d.rounded_rectangle((x0, y0, x1, y1), radius=10, outline=colour, width=3)
        text = str(part.get("label") or "")[:40]
        if text:
            top = max(0, y0 - 18)
            d.rectangle((x0, top, x0 + d.textlength(text) + 10, top + 16), fill=colour)
            d.text((x0 + 5, top + 2), text, fill="#08101c")
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, quality=90)
    return out


def _camera(question: str, player) -> None:
    try:
        from google.genai import types

        from actions.screen_processor import _capture_camera
        from core import gemini
        jpeg, mime = _capture_camera()
        resp = gemini.call([types.Part.from_bytes(data=jpeg, mime_type=mime), _ASK.format(question=question)],
                           tier=gemini.SMART, timeout_ms=40_000, vision=True)
        data = gemini.parse_json(getattr(resp, "text", "") or "", default=None)
        if not isinstance(data, dict):
            player.request_say("Tell the user you could not make out what they are holding; ask them to hold it closer.")
            return
        path = label(jpeg, data.get("parts") or [], OUT)
        player.show_image(str(path), str(data.get("name") or "What you're holding")[:60])
        player.request_say("Say this to the user in your own voice, briefly: " + str(data.get("say") or data.get("name")))
    except Exception as e:
        player.write_log(f"ERR: look_closer — {e}")
        player.request_say(f"Tell the user in one sentence that you couldn't use the camera: {str(e)[:100]}")


def run(parameters: dict, player=None, session_memory=None) -> str:
    p = parameters or {}
    if player is None:
        return "That needs the main window."
    if str(p.get("source") or "camera").lower() == "screen":
        player.pick_region()
        return "Drag a box around the thing you mean."
    threading.Thread(target=_camera, args=(str(p.get("question") or "What is this?"), player),
                     daemon=True, name="look-closer").start()
    return "Hold it still for a second while I look."
