"""
core/omniroute.py — OmniRoute as the assistant's brain, with combos.

OmniRoute (https://github.com/diegosouzapw/OmniRoute) is a local AI gateway:
one OpenAI-compatible address, http://localhost:20128/v1, in front of hundreds
of providers. A **combo** is a named list of models with a routing strategy
(fallback, round-robin, cheapest first ...). You send the combo's name as the
model, and OmniRoute tries its targets until one answers.

This module connects JARVIS to it in one call and lets every kind of work use
its own combo:

    main     the default combo (also what the pipeline engine talks to)
    fast     short one-shot jobs — classification, one-line decisions
    smart    reasoning, long documents, screen reading
    coding   the coding agent, the website builder, the 3-D model maker
    vision   anything with a picture in it (leave empty to use smart)

Nothing here imports Qt, so it can be used from plugins (worker threads), the
settings dialog (Qt thread) and core.gemini alike. Every function returns a
plain value or a short error string and never raises.
"""
from __future__ import annotations

import json
import threading
import time

PID = "openai_compat@omniroute"          # the provider id, as the panel stores it
NAMESPACE = "omniroute"                  # per-tier combos live in plugin_config
DEFAULT_URL = "http://127.0.0.1:20128/v1"
TIERS = ("main", "fast", "smart", "coding", "vision")

# Combos OmniRoute builds for you with no setup (from its README).
AUTO_COMBOS = (
    "auto", "auto/fast", "auto/cheap", "auto/coding", "auto/smart",
    "auto/thrifty", "auto/vision", "auto/coding:free", "auto/subscription",
)

_models_cache: tuple[float, list[dict]] = (0.0, [])
_lock = threading.Lock()


# ── settings ─────────────────────────────────────────────────────────────────
def settings() -> dict:
    """Everything the dialog shows: url, key, combos per tier, flags."""
    try:
        from memory import config_manager as cm
        prov = cm.get_provider_config(PID)
        combos = cm.get_plugin_config(NAMESPACE)
        return {
            "url": prov.get("base_url") or DEFAULT_URL,
            "key": prov.get("api_key") or "",
            "main": prov.get("model") or combos.get("main") or "auto",
            "fast": combos.get("fast", ""),
            "smart": combos.get("smart", ""),
            "coding": combos.get("coding", ""),
            "vision": combos.get("vision", ""),
            "first": bool(cm.get_sidecar_first()) and cm.get_sidecar_provider() == PID,
            "connected": cm.get_sidecar_provider() == PID,
            "coding_on": cm.get_coding_provider() == PID,
        }
    except Exception:
        return {"url": DEFAULT_URL, "key": "", "main": "auto", "fast": "",
                "smart": "", "coding": "", "vision": "", "first": False,
                "connected": False, "coding_on": False}


def connected() -> bool:
    return bool(settings().get("connected"))


def combo_for(tier: str) -> str:
    """The combo to send for one kind of work, or '' to use the main one."""
    t = (tier or "").strip().lower()
    if t not in TIERS or t == "main":
        return ""
    try:
        from memory import config_manager as cm
        return str(cm.get_plugin_config(NAMESPACE).get(t) or "").strip()
    except Exception:
        return ""


def save(url: str = None, key: str = None, main: str = None,
         combos: dict | None = None, first: bool = None,
         coding_on: bool = None, enable: bool = True) -> str:
    """Store the connection and the combos, and switch JARVIS over to it."""
    try:
        from memory import config_manager as cm
        values = {"catalog": "omniroute"}
        if url is not None:
            values["base_url"] = (url or DEFAULT_URL).strip()
        if key is not None:
            values["api_key"] = (key or "").strip()
        if main is not None:
            values["model"] = (main or "auto").strip()
        # A gateway in front of cloud models needs no local tool budget.
        values.update({"max_tools": "", "max_tool_chars": ""})
        cm.save_provider_config(PID, values)
        if combos:
            cm.save_plugin_config(NAMESPACE, {
                k: str(v or "").strip() for k, v in combos.items() if k in TIERS})
        if enable:
            cm.save_sidecar_provider(PID)
        if first is not None:
            cm.save_sidecar_first(bool(first))
        if coding_on is not None:
            cm.save_coding_provider(PID if coding_on else "")
        global _models_cache
        _models_cache = (0.0, [])
        return "ok"
    except Exception as e:
        return f"could not save OmniRoute settings: {e}"


def disconnect() -> str:
    try:
        from memory import config_manager as cm
        if cm.get_sidecar_provider() == PID:
            cm.save_sidecar_provider("")
            cm.save_sidecar_first(False)
        if cm.get_coding_provider() == PID:
            cm.save_coding_provider("")
        return "ok"
    except Exception as e:
        return f"could not disconnect: {e}"


# ── talking to the gateway ───────────────────────────────────────────────────
def _base(url: str = "") -> str:
    try:
        from providers.llm_openai import _normalise
        return _normalise(url or settings()["url"])
    except Exception:
        u = (url or DEFAULT_URL).rstrip("/").replace("localhost", "127.0.0.1")
        return u if u.endswith("/v1") else u + "/v1"


def _headers(key: str = None) -> dict:
    k = settings()["key"] if key is None else key
    h = {"Content-Type": "application/json"}
    if k:
        h["Authorization"] = f"Bearer {k}"
    return h


def list_models(url: str = "", key: str = None, refresh: bool = False) -> tuple[list[dict], str]:
    """([{id, combo: bool, owned_by}], error). Combos come first."""
    global _models_cache
    with _lock:
        if not refresh and not url and _models_cache[1] and time.time() - _models_cache[0] < 60:
            return list(_models_cache[1]), ""
    try:
        import httpx
        r = httpx.get(_base(url) + "/models", headers=_headers(key), timeout=8.0)
        if r.status_code == 401:
            return [], "OmniRoute refused the key (401). Create one under Dashboard → API Keys."
        r.raise_for_status()
        data = r.json()
        rows = data.get("data", data) if isinstance(data, dict) else data
        out = []
        for m in rows or []:
            mid = str((m or {}).get("id") or "").strip() if isinstance(m, dict) else str(m)
            if not mid:
                continue
            owner = str(m.get("owned_by", "")) if isinstance(m, dict) else ""
            is_combo = ("combo" in owner.lower() or mid.startswith("auto")
                        or (isinstance(m, dict) and (m.get("type") == "combo" or m.get("combo")))
                        or "/" not in mid)
            out.append({"id": mid, "combo": bool(is_combo), "owned_by": owner})
        have = {m["id"] for m in out}
        for a in AUTO_COMBOS:
            if a not in have:
                out.append({"id": a, "combo": True, "owned_by": "omniroute-auto"})
        out.sort(key=lambda m: (not m["combo"], m["id"]))
        if not url:
            with _lock:
                _models_cache = (time.time(), out)
        return out, ""
    except Exception as e:
        msg = str(e)
        if "Connect" in type(e).__name__ or "refused" in msg.lower():
            return [], ("OmniRoute is not running at that address. Start it with "
                        "`npx omniroute` (or `omniroute`) and try again.")
        return [], f"could not list models: {msg[:160]}"


def combos(url: str = "", key: str = None) -> list[str]:
    models, _ = list_models(url, key)
    return [m["id"] for m in models if m["combo"]]


def test(url: str = "", key: str = None, model: str = "") -> tuple[bool, str]:
    """One tiny completion. (ok, what happened)."""
    try:
        import httpx
        body = {"model": model or settings()["main"] or "auto",
                "messages": [{"role": "user", "content": "Reply with the single word: online"}],
                "max_tokens": 8, "stream": False}
        t0 = time.time()
        r = httpx.post(_base(url) + "/chat/completions", headers=_headers(key),
                       content=json.dumps(body), timeout=30.0)
        dt = time.time() - t0
        if r.status_code >= 400:
            try:
                err = r.json().get("error", {})
                err = err.get("message") if isinstance(err, dict) else err
            except Exception:
                err = r.text[:160]
            return False, f"HTTP {r.status_code}: {str(err)[:160]}"
        j = r.json()
        txt = (j.get("choices") or [{}])[0].get("message", {}).get("content", "")
        used = j.get("model") or body["model"]
        return True, f"{used} answered in {dt:.1f}s: {str(txt).strip()[:40]}"
    except Exception as e:
        return False, f"{type(e).__name__}: {str(e)[:160]}"
