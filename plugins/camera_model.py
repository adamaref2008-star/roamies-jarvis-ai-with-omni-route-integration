"""
camera_model — hold something up to the camera and get a 3-D model of it.

    "Make a 3D model of what I'm holding"
    "Scan this mug and make it a 3D model, but make it look like gold"

What happens (all on a worker thread; run() returns at once):
  1. LOOK    Three frames from your webcam, about a second apart — turn the
             object slowly and the model sees more sides. Each frame flashes in
             the HUD's camera preview so you know what was captured.
  2. STUDY   A vision model breaks the object down into parts: shapes, sizes,
             proportions, colours, materials (JSON).
  3. BUILD   The coding model (OmniRoute's coding combo when connected) writes
             one self-contained Three.js page that builds the object from those
             parts: real lighting, shadows, orbit controls, auto-rotate, and an
             EXPORT .GLB button so you can drop it into Blender, Unity or a site.
  4. SHOW    The Studio panel types the code in as it arrives and switches to the
             live 3-D preview. Saved to Documents/Jarvis Models/<name>/.

Frames are sent to the configured model only for this job and the photos are
saved next to the model so you can see what it was made from.
"""
from __future__ import annotations

import io
import json
import re
import threading
import time
from pathlib import Path

PLUGIN = {
    "name": "camera_model",
    "description": (
        "Uses the webcam to make a 3-D MODEL of an object the user holds up "
        "(or of themselves / the scene), shown live in the Studio panel with a "
        "rotating preview and saved as an HTML viewer that can export .glb. Use "
        "for 'make a 3D model of this', 'scan this with the camera', 'turn what "
        "I'm holding into a model'. `request` carries any extra wishes (style, "
        "material, 'make it low-poly', 'make it a game asset')."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "request": {"type": "STRING", "description": "Extra wishes for the model, optional."},
        },
        "required": [],
    },
    "behavior": "NON_BLOCKING",
    "tier": "extra",
    "brief": 'Make a 3-D model from the webcam.'
}

_busy = threading.Lock()


def _say(player, text: str) -> None:
    try:
        if player is not None and callable(getattr(player, "request_say", None)):
            player.request_say(text)
    except Exception:
        pass


def _log(player, msg: str) -> None:
    try:
        if player is not None:
            player.write_log(msg)
    except Exception:
        pass


def _grab_frames(player, n: int = 3, gap: float = 1.1) -> list[bytes]:
    import cv2
    from core import cameras
    idx = cameras.chosen()
    idx = 0 if idx is None else idx
    cap = None
    try:
        cap = cameras.open_fast(idx) or cameras.open_index(idx)
    except Exception:
        cap = None
    if cap is None or not cap.isOpened():
        who = ""
        try:
            who = cameras.in_use_by()
        except Exception:
            pass
        raise RuntimeError("the camera could not be opened" + (f" — {who} is using it" if who else ""))
    shots: list[bytes] = []
    try:
        for _ in range(8):                  # let exposure settle
            cap.read()
            time.sleep(0.03)
        for i in range(n):
            frame = None
            for _ in range(4):
                ok, f = cap.read()
                if ok and f is not None:
                    frame = f
            if frame is None:
                continue
            ok, jpg = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 88])
            if ok:
                b = jpg.tobytes()
                shots.append(b)
                try:
                    player.show_camera_frame(b)
                except Exception:
                    pass
            if i < n - 1:
                time.sleep(gap)
    finally:
        try:
            cap.release()
        except Exception:
            pass
    return shots


_STUDY = """You are a 3-D modeller studying photos of ONE object (several angles of the same thing).
User's wishes: {wish}
Describe it so it can be rebuilt from primitive shapes. Reply with JSON only:
{{"name": "short-name", "summary": "one sentence",
  "size_cm": [width, height, depth],
  "parts": [{{"name": "...", "shape": "box|sphere|cylinder|cone|torus|capsule|lathe|extrude",
             "size": "dimensions relative to the whole", "position": "where on the object",
             "rotation": "if any", "colour": "#rrggbb", "material": "matte|glossy|metal|glass|fabric|wood|plastic",
             "detail": "edges, bevels, text, patterns"}}],
  "style_notes": "how to make it look good"}}
Use 4 to 18 parts. If it is a person, model a stylised bust."""

_BUILD = """Write ONE complete, self-contained HTML file that renders this object in 3-D with Three.js.

OBJECT (from a camera scan):
{spec}
User's wishes: {wish}

Requirements:
- Load Three.js as an ES module from https://unpkg.com/three@0.160.0/build/three.module.js with an importmap
  ("three" and "three/addons/" -> https://unpkg.com/three@0.160.0/examples/jsm/).
- Build the object from the parts with real geometry (BoxGeometry with rounded edges via RoundedBoxGeometry
  where it helps, LatheGeometry for turned shapes, ExtrudeGeometry for flat outlines, TorusGeometry for
  handles…). Group the parts under one THREE.Group named after the object. Keep proportions right.
- MeshPhysicalMaterial / MeshStandardMaterial matching the colours and materials; RoomEnvironment for
  reflections; ACESFilmic tone mapping; soft shadows on a subtle ground; devicePixelRatio up to 2.
- OrbitControls with damping and slow auto-rotate; the camera frames the object on load and on resize.
- A small dark HUD overlay (top-left) with the object's name and summary, and buttons:
  "Auto-rotate", "Wireframe", and "Export .GLB" (GLTFExporter, binary, downloads <name>.glb).
- Smooth 60 fps, no console errors, no external assets except the three.js modules.
Reply with the HTML only, starting with <!DOCTYPE html>."""


def _html_of(text: str) -> str:
    text = (text or "").strip()
    m = re.search(r"```(?:html)?\s*(<!DOCTYPE.*?)```", text, re.S | re.I)
    if m:
        return m.group(1).strip()
    i = text.lower().find("<!doctype")
    return text[i:].strip() if i >= 0 else ""


def _job(params: dict, player) -> None:
    from core import gemini, studio
    wish = str(params.get("request") or "").strip() or "faithful to the object, nicely lit"
    folder = None
    try:
        _say(player, "Tell the user in one short sentence to hold the object up to the camera "
                     "and turn it slowly for three seconds.")
        time.sleep(2.0)
        _log(player, "3D: capturing the camera…")
        shots = _grab_frames(player)
        if not shots:
            raise RuntimeError("the camera gave no pictures")

        from PIL import Image
        images = [Image.open(io.BytesIO(b)) for b in shots]
        _log(player, "3D: studying the object…")
        resp = gemini.call([_STUDY.format(wish=wish), *images], tier=gemini.SMART,
                           timeout_ms=90_000, vision=True)
        raw = (getattr(resp, "text", None) or "") if resp is not None else ""
        spec = gemini.parse_json(raw, default=None)
        if not isinstance(spec, dict) or not spec.get("parts"):
            raise RuntimeError("the vision model could not make out the object")

        name = re.sub(r"[^a-z0-9-]+", "-", str(spec.get("name") or "model").lower()).strip("-")[:40] or "model"
        folder = Path.home() / "Documents" / "Jarvis Models" / f"{name}-{time.strftime('%m%d-%H%M')}"
        folder.mkdir(parents=True, exist_ok=True)
        for i, b in enumerate(shots, 1):
            (folder / f"photo-{i}.jpg").write_bytes(b)
        (folder / "scan.json").write_text(json.dumps(spec, indent=2, ensure_ascii=False), encoding="utf-8")

        studio.begin(player, f"3-D model — {spec.get('name') or name}", kind="web", folder=str(folder))
        studio.plan({"scan.json": "what the camera saw", "index.html": "the 3-D viewer"})
        studio.file("scan.json", json.dumps(spec, indent=2, ensure_ascii=False), "json", "done",
                    folder / "scan.json")
        studio.note(f"Saw: {spec.get('summary', '')[:160]}")
        studio.state("index.html", "writing")
        _log(player, "3D: writing the model…")

        try:
            from memory.config_manager import get_coding_provider
            prov = get_coding_provider()
        except Exception:
            prov = ""
        resp = gemini.call(_BUILD.format(spec=json.dumps(spec, ensure_ascii=False), wish=wish),
                           tier=gemini.SMART, timeout_ms=180_000, provider=prov)
        html = _html_of((getattr(resp, "text", None) or "") if resp is not None else "")
        if len(html) < 400 or "three" not in html.lower():
            raise RuntimeError("the coding model did not return a working page")
        out = folder / "index.html"
        out.write_text(html, encoding="utf-8")
        studio.file("index.html", html, "html", "done", out)
        studio.finish("done", f"{spec.get('name')}: {len(spec.get('parts', []))} parts. "
                              f"Saved to {folder}")
        _log(player, f"3D: model ready — {out}")
        _say(player, f"Tell the user in one short sentence that the 3-D model of the "
                     f"{spec.get('name') or 'object'} is ready in the Studio panel, and that the "
                     f"Export button saves a .glb file.")
    except Exception as e:
        try:
            studio.finish("failed", str(e)[:200])
        except Exception:
            pass
        _log(player, f"ERR: 3D model — {e}")
        _say(player, f"Tell the user in one sentence that making the 3-D model failed: {str(e)[:140]}.")
    finally:
        try:
            _busy.release()
        except RuntimeError:
            pass


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        if not _busy.acquire(blocking=False):
            return "I'm already making a model. One at a time."
        threading.Thread(target=_job, args=(parameters or {}, player), daemon=True,
                         name="camera-model").start()
        return "Hold it up to the camera and turn it slowly. I'll build the model in the Studio."
    except Exception as e:
        try:
            _busy.release()
        except RuntimeError:
            pass
        return f"Camera model failed to start: {e}"
