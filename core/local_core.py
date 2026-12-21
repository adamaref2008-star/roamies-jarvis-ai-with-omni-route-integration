"""
core/local_core.py — ULTRON LOCAL CORE: a brain that lives on this PC.

Built on Ollama (https://ollama.com), which the app already speaks to. This
module adds what makes it a dependable part of Ultron:

    setup()        checks the GPU, picks models that fit it, connects Ollama
    pull(model)    downloads a model in the background, with progress
    status()       installed models, the one loaded now, GPU memory, Ollama up?
    unload()       frees the GPU memory a model is holding
    private(job)   the provider to use for a job that should stay on this PC

ROUTING (no setting to fiddle with — it follows what is available)
    private jobs   the titles of what you study, grading your answers, marking
                   your exams, your own notes: local first when the local core
                   is on, cloud only if the local model can't answer
    everything     cloud first (faster, cleverer), and the local model as the
    else           LAST rung of every ladder — so with no internet, Ultron's
                   one-shot jobs still get an answer from this PC
    the voice      stays Gemini Live (it is a live audio model; a local model
                   can't hold that conversation)

Models are chosen by GPU memory (nvidia-smi); Ollama unloads an idle model
by itself after a few minutes, and unload() does it at once.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import threading
import urllib.request

OLLAMA = "http://127.0.0.1:11434"
PID = "ollama"
_pulls: dict[str, dict] = {}


def _cfg() -> dict:
    try:
        from memory.config_manager import load_api_keys
        return load_api_keys().get("local_core") or {}
    except Exception:
        return {}


def enabled() -> bool:
    return bool(_cfg().get("enabled"))


def _api(path: str, body: dict | None = None, timeout: float = 4.0):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(OLLAMA + path, data=data,
                                 headers={"Content-Type": "application/json"},
                                 method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        raw = r.read().decode("utf-8", "replace")
    return json.loads(raw) if raw.strip().startswith(("{", "[")) else raw


def ollama_up() -> bool:
    try:
        _api("/api/tags", timeout=1.5)
        return True
    except Exception:
        return False


def gpu() -> dict:
    """{"name","vram_mb","used_mb"} from nvidia-smi, or {} when there's no NVIDIA GPU."""
    exe = shutil.which("nvidia-smi")
    if not exe:
        return {}
    try:
        out = subprocess.run([exe, "--query-gpu=name,memory.total,memory.used", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=6).stdout.strip().splitlines()
        name, total, used = [x.strip() for x in out[0].split(",")]
        return {"name": name, "vram_mb": int(float(total)), "used_mb": int(float(used))}
    except Exception:
        return {}


def ram_gb() -> float:
    try:
        import psutil
        return round(psutil.virtual_memory().total / 1e9, 1)
    except Exception:
        return 0.0


def recommend(vram_mb: int | None = None, ram: float | None = None) -> dict:
    """Models that fit this PC: one for text, one that can read pictures."""
    v = gpu().get("vram_mb", 0) if vram_mb is None else vram_mb
    r = ram_gb() if ram is None else ram
    if v >= 20000:
        return {"text": "qwen2.5:32b", "vision": "qwen2.5vl:7b", "why": f"{v // 1024} GB of GPU memory"}
    if v >= 11000:
        return {"text": "qwen2.5:14b", "vision": "qwen2.5vl:7b", "why": f"{v // 1024} GB of GPU memory"}
    if v >= 7000:
        return {"text": "qwen2.5:7b", "vision": "qwen2.5vl:3b", "why": f"{v // 1024} GB of GPU memory"}
    if v >= 4000 or r >= 16:
        return {"text": "qwen2.5:3b", "vision": "moondream", "why": "a small GPU or none: small models, slower"}
    return {"text": "qwen2.5:1.5b", "vision": "", "why": "limited memory: only a tiny model fits"}


def installed() -> list[dict]:
    try:
        return [{"name": m["name"], "gb": round(m.get("size", 0) / 1e9, 1)}
                for m in (_api("/api/tags") or {}).get("models", [])]
    except Exception:
        return []


def loaded() -> list[dict]:
    try:
        return [{"name": m["name"], "vram_gb": round(m.get("size_vram", 0) / 1e9, 1)}
                for m in (_api("/api/ps") or {}).get("models", [])]
    except Exception:
        return []


def pull(model: str) -> str:
    """Download a model in the background. Progress in _pulls[model]."""
    if model in _pulls and _pulls[model].get("state") == "downloading":
        return f"{model} is already downloading."
    _pulls[model] = {"state": "downloading", "pct": 0}

    def work():
        try:
            req = urllib.request.Request(OLLAMA + "/api/pull", data=json.dumps({"model": model}).encode(),
                                         headers={"Content-Type": "application/json"}, method="POST")
            with urllib.request.urlopen(req, timeout=7200) as r:
                for line in r:
                    try:
                        d = json.loads(line)
                    except Exception:
                        continue
                    if d.get("total"):
                        _pulls[model]["pct"] = int(100 * d.get("completed", 0) / d["total"])
                    if d.get("error"):
                        raise RuntimeError(d["error"])
            _pulls[model] = {"state": "done", "pct": 100}
        except Exception as e:
            _pulls[model] = {"state": "failed", "error": str(e)[:200]}
    threading.Thread(target=work, daemon=True, name=f"pull-{model}").start()
    return f"Downloading {model} in the background."


def unload() -> str:
    names = [m["name"] for m in loaded()]
    for n in names:
        try:
            _api("/api/generate", {"model": n, "keep_alive": 0}, timeout=10)
        except Exception:
            pass
    return f"Unloaded {len(names)} model(s); the GPU memory is free." if names else "No model was loaded."


def setup(model: str = "") -> str:
    """Connect Ollama as Ultron's local brain, with a model that fits this PC."""
    from memory.config_manager import save_provider_config, update_config
    if not ollama_up():
        hint = "" if shutil.which("ollama") else " Install it from ollama.com first (free), then ask again."
        try:
            from core.llm_client import ensure_ollama_running
            if shutil.which("ollama") and ensure_ollama_running(timeout=12):
                hint = ""
        except Exception:
            pass
        if hint or not ollama_up():
            return "Ollama isn't running." + hint
    rec = recommend()
    model = model or rec["text"]
    have = {m["name"] for m in installed()}
    save_provider_config(PID, {"base_url": OLLAMA + "/v1", "model": model})
    update_config(local_core={"enabled": True, "model": model, "vision": rec.get("vision", "")})
    msg = f"Local core on with {model} ({rec['why']})."
    if model not in have and f"{model}:latest" not in have:
        msg += " " + pull(model)
    return msg + " Private jobs now stay on this PC, and it's the backup brain when the internet is down."


def disable() -> str:
    from memory.config_manager import update_config
    update_config(local_core={**_cfg(), "enabled": False})
    return "Local core off: everything uses the cloud models again."


def private(job: str = "") -> str:
    """The provider for a job that should stay on this PC, or '' (cloud)."""
    return PID if enabled() and ollama_up() else ""


def status() -> dict:
    up = ollama_up()
    g = gpu()
    return {"enabled": enabled(), "ollama": up, "model": _cfg().get("model", ""), "gpu": g,
            "ram_gb": ram_gb(), "installed": installed() if up else [], "loaded": loaded() if up else [],
            "pulls": dict(_pulls), "recommended": recommend(g.get("vram_mb", 0))}
