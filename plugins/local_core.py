"""local_core — Ultron's own brain on this PC (core/local_core.py)."""
from __future__ import annotations

PLUGIN = {
    "name": "local_core",
    "description": (
        "ULTRON LOCAL CORE: AI models running on this PC with Ollama. 'setup' (picks models that fit the "
        "GPU, connects them, downloads if needed), 'status' (models installed and loaded, GPU memory), "
        "'pull' (model: download another), 'unload' (free the GPU memory), 'off'. When on: private jobs "
        "(what you study, grading your answers) stay on this PC, and it answers when the internet is down."
    ),
    "parameters": {"type": "OBJECT", "properties": {
        "action": {"type": "STRING", "description": "setup | status | pull | unload | off"},
        "model": {"type": "STRING", "description": "For setup/pull: an Ollama model name, e.g. qwen2.5:14b."}},
        "required": []},
    "tier": "core",
    "brief": "Local Core: local AI models on this PC (private jobs, offline backup), managed by voice.",
}


def run(parameters: dict, player=None, session_memory=None) -> str:
    try:
        from core import local_core as lc
        p = parameters or {}
        a = str(p.get("action") or "status").lower()
        if a == "setup":
            return lc.setup(str(p.get("model") or ""))
        if a == "pull":
            return lc.pull(str(p.get("model") or lc.recommend()["text"]))
        if a == "unload":
            return lc.unload()
        if a == "off":
            return lc.disable()
        s = lc.status()
        g = s["gpu"]
        out = [f"Local core: {'ON' if s['enabled'] else 'off'}; Ollama {'running' if s['ollama'] else 'not running'}."]
        out.append(f"GPU: {g['name']} ({g['vram_mb'] // 1024} GB, {g['used_mb'] // 1024} GB used)." if g else "No NVIDIA GPU found.")
        out.append(f"Recommended for this PC: {s['recommended']['text']}" + (f" + {s['recommended']['vision']} for pictures" if s['recommended'].get('vision') else "") + f" ({s['recommended']['why']}).")
        if s["installed"]:
            out.append("Installed: " + ", ".join(f"{m['name']} ({m['gb']} GB)" for m in s["installed"]))
        if s["loaded"]:
            out.append("Loaded now: " + ", ".join(f"{m['name']} ({m['vram_gb']} GB GPU)" for m in s["loaded"]))
        for m, st in s["pulls"].items():
            out.append(f"Downloading {m}: {st.get('pct', 0)}% ({st.get('state')})")
        return " ".join(out)
    except Exception as e:
        return f"local_core failed: {e}"
