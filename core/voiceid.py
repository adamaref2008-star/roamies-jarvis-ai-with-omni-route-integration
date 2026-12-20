"""
core/voiceid.py — Voice ID: the assistant answers YOUR voice, not the TV's.

ENROL once: about 15 seconds of you reading anything aloud. A speaker-recognition
network (WeSpeaker ResNet-34, trained on VoxCeleb, run with sherpa-onnx on the
CPU) turns that into a voiceprint — 256 numbers — saved in config/voiceprint.npy.
The recording itself is never saved and nothing is uploaded.

THEN, every utterance is checked before it is sent anywhere:

    silence ──speech──► PENDING: buffer the first ~1.2 s (nothing is sent yet)
                         │  a worker thread compares it with your voiceprint
                         ├── you  ──► OPEN: the buffered audio goes out at once, then live
                         └── not  ──► CLOSED: dropped until the next silence
    OPEN / CLOSED ──1 s of silence──► back to silence
    OPEN: re-checked every few seconds of speech, so a TV that starts talking
          straight after you is cut off.

The audio thread only ever appends to a buffer; the network runs on its own
thread, so the microphone never stutters. If anything is missing (the package,
the model) the gate is open — Voice ID must never make the assistant deaf.
"""
from __future__ import annotations

import threading
import time
from pathlib import Path

import numpy as np

SR = 16000
MODEL_URL = ("https://github.com/k2-fsa/sherpa-onnx/releases/download/"
             "speaker-recongition-models/wespeaker_en_voxceleb_resnet34.onnx")
MODEL_NAME = "wespeaker_en_voxceleb_resnet34.onnx"
DEFAULT_THRESHOLD = 0.45
LEARN_SECONDS = 10.0          # how much of the owner's natural speech the voiceprint is made from
_BASE = Path(__file__).resolve().parent.parent


def model_path() -> Path:
    return _BASE / "models" / "voiceid" / MODEL_NAME


def print_path() -> Path:
    return _BASE / "config" / "voiceprint.npy"


def available() -> tuple[bool, str]:
    try:
        import sherpa_onnx  # noqa: F401
    except Exception:
        return False, "the 'sherpa-onnx' package is not installed (pip install sherpa-onnx)"
    return True, ""


def ensure_model(log=print) -> Path:
    """The model file, downloaded once (26 MB) if it is not there yet."""
    p = model_path()
    if p.is_file() and p.stat().st_size > 1_000_000:
        return p
    p.parent.mkdir(parents=True, exist_ok=True)
    log("SYS: Voice ID — downloading the speaker model (26 MB, once)…")
    import httpx
    tmp = p.with_suffix(".part")
    with httpx.stream("GET", MODEL_URL, follow_redirects=True, timeout=120.0) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for chunk in r.iter_bytes(1 << 16):
                f.write(chunk)
    tmp.replace(p)
    return p


_ext = None
_ext_lock = threading.Lock()


def _extractor():
    global _ext
    with _ext_lock:
        if _ext is None:
            import sherpa_onnx
            cfg = sherpa_onnx.SpeakerEmbeddingExtractorConfig(model=str(ensure_model()),
                                                              num_threads=1)
            _ext = sherpa_onnx.SpeakerEmbeddingExtractor(cfg)
        return _ext


def embed(samples: np.ndarray, sr: int = SR) -> np.ndarray:
    """A unit-length voiceprint for float32 mono samples in [-1, 1]."""
    ext = _extractor()
    st = ext.create_stream()
    st.accept_waveform(sample_rate=sr, waveform=np.asarray(samples, dtype=np.float32))
    st.input_finished()
    v = np.asarray(ext.compute(st), dtype=np.float32)
    n = float(np.linalg.norm(v)) or 1.0
    return v / n


def to_float(pcm16: bytes | np.ndarray) -> np.ndarray:
    a = np.frombuffer(pcm16, dtype=np.int16) if isinstance(pcm16, (bytes, bytearray)) \
        else np.asarray(pcm16).reshape(-1)
    if a.dtype != np.float32:
        a = a.astype(np.float32) / 32768.0
    return a


def voiced(x: np.ndarray, frame: int = 480) -> np.ndarray:
    """Only the loud-enough frames (drops the pauses between words)."""
    if x.size < frame:
        return x
    n = x.size // frame
    fr = x[: n * frame].reshape(n, frame)
    e = np.sqrt((fr ** 2).mean(axis=1))
    thr = max(0.008, float(np.percentile(e, 30)) * 1.5)
    keep = fr[e > thr]
    return keep.reshape(-1) if keep.size else x


def enrol_from(samples: np.ndarray, sr: int = SR) -> tuple[np.ndarray, float]:
    """Voiceprint from a recording: the average of 3-second windows. Also returns
    how consistent the windows were (0..1), as a quality check."""
    x = voiced(samples)
    if x.size < sr * 4:
        raise ValueError("not enough speech — read aloud for about 15 seconds")
    win, hop = sr * 3, int(sr * 1.5)
    embs = [embed(x[i:i + win], sr) for i in range(0, max(1, x.size - win + 1), hop)]
    m = np.mean(embs, axis=0)
    m /= float(np.linalg.norm(m)) or 1.0
    consistency = float(np.mean([float(e @ m) for e in embs]))
    return m.astype(np.float32), consistency


def calibrate(samples: np.ndarray, vp: np.ndarray, sr: int = SR) -> float:
    """A threshold from the user's own short snippets: comfortably under how
    they score, so the gate accepts them on a 1.2 s start but not much else."""
    x = voiced(samples)
    win = int(sr * 1.3)
    scores = [float(embed(x[i:i + win], sr) @ vp) for i in range(0, max(1, x.size - win), win)]
    if not scores:
        return DEFAULT_THRESHOLD
    low = float(np.percentile(scores, 15))
    return float(min(0.60, max(0.32, low - 0.12)))


def save_print(v: np.ndarray) -> None:
    p = print_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    np.save(p, v.astype(np.float32))


def load_print() -> np.ndarray | None:
    try:
        v = np.load(print_path())
        return v.astype(np.float32) if v.size >= 64 else None
    except Exception:
        return None


def settings() -> dict:
    try:
        from memory.config_manager import get_plugin_config
        return get_plugin_config("voice_id")
    except Exception:
        return {}


# ── the gate in front of the microphone ─────────────────────────────────────
class MicGate:
    IDLE, PENDING, OPEN, CLOSED = range(4)

    def __init__(self, sr: int = SR):
        self.sr = sr
        self.state = self.IDLE
        self.buf: list[bytes] = []
        self.pre: list[bytes] = []          # 0.3 s before speech starts
        self.speech_s = 0.0
        self.silence_s = 0.0
        self.since_check = 0.0
        self.noise = 0.004
        self._job: threading.Thread | None = None
        self._verdict: bool | None = None
        self._recheck_audio: list[bytes] = []
        self.last_score: float | None = None
        self.print = load_print()
        cfg = settings()
        self.threshold = float(cfg.get("threshold") or DEFAULT_THRESHOLD)
        self.on_reject = None               # callable(score, clear) — "you are not my creator"
        self.on_learned = None              # callable(quality) — the voice was learned
        self.on_learning = None             # callable(fraction) — progress while learning
        self._cfg_t = 0.0
        self._enabled = False
        self._auto = False                  # listen-once learning armed (not enrolled yet)
        self._learn: list[bytes] = []
        self._learn_s = 0.0
        self._learning = False
        self._last_pct = -1

    def enabled(self) -> bool:
        now = time.monotonic()
        if now - self._cfg_t > 2.0:
            self._cfg_t = now
            cfg = settings()
            self._enabled = bool(cfg.get("on")) and bool(cfg.get("enrolled"))
            self._auto = (not cfg.get("enrolled")) and cfg.get("auto_learn", True) is not False
            self.threshold = float(cfg.get("threshold") or DEFAULT_THRESHOLD)
            if self._enabled and self.print is None:
                self.print = load_print()
            if self.print is None or not available()[0]:
                self._enabled = False
        return self._enabled

    def _verify(self, pcm: bytes, recheck: bool = False):
        try:
            x = voiced(to_float(pcm))
            score = float(embed(x, self.sr) @ self.print)
            self.last_score = score
            ok = score >= (self.threshold - (0.08 if recheck else 0.0))
        except Exception as e:
            print(f"[VoiceID] check failed, letting it through: {e}")
            ok = True
        self._verdict = ok
        if not ok and callable(self.on_reject):
            try:
                # "clear": far enough under the line that it is surely somebody else,
                # not the owner having an odd moment — only then is it said out loud.
                clear = self.last_score is not None and self.last_score < self.threshold - 0.10
                self.on_reject(self.last_score, clear)
            except Exception:
                pass

    def feed(self, block: bytes, level: float) -> list[bytes]:
        """One microphone block in, the blocks to send now out (maybe none)."""
        if not self.enabled():
            if self._auto:
                self._listen_once(block, level)
            return [block]
        dur = len(block) / 2 / self.sr
        loud = level > max(0.012, self.noise * 3.0)
        if not loud:
            self.noise += (level - self.noise) * 0.05
            self.silence_s += dur
        else:
            self.silence_s = 0.0
            self.speech_s += dur

        if self.state == self.IDLE:
            self.pre.append(block)
            while len(self.pre) > max(1, int(0.3 / max(dur, 1e-3))):
                self.pre.pop(0)
            if loud:
                self.state = self.PENDING
                self.buf = list(self.pre)
                self.pre = []
                self.speech_s = dur
                self._verdict = None
                self._job = None
            return []

        if self.state == self.PENDING:
            self.buf.append(block)
            if self.silence_s > 0.8 and self._job is None:
                self._reset()                    # a cough, a click: never verified, never sent
                return []
            if self._job is None and self.speech_s >= 1.2:
                pcm = b"".join(self.buf)
                self._job = threading.Thread(target=self._verify, args=(pcm,), daemon=True)
                self._job.start()
            if self._verdict is True:
                self.state, self.since_check = self.OPEN, 0.0
                out, self.buf = self.buf, []
                return out
            if self._verdict is False:
                self.state, self.buf = self.CLOSED, []
            return []

        if self.silence_s > 1.0:
            self._reset()
            return [block] if self.state == self.OPEN else []

        if self.state == self.OPEN:
            # re-check every ~4 s of speech, so a TV that takes over is cut off
            if loud:
                self.since_check += dur
                self._recheck_audio.append(block)
            if self.since_check > 4.0 and (self._job is None or not self._job.is_alive()):
                pcm = b"".join(self._recheck_audio[-int(2.0 / max(dur, 1e-3)):])
                self._recheck_audio, self.since_check, self._verdict = [], 0.0, None
                self._job = threading.Thread(target=self._verify, args=(pcm, True), daemon=True)
                self._job.start()
            if self._verdict is False:
                self.state = self.CLOSED
                return []
            return [block]

        return []                                # CLOSED

    # ── listen once: the owner's first ~10 s of speech becomes the voiceprint ──
    def _listen_once(self, block: bytes, level: float) -> None:
        if self._learning or level < 0.015 or not available()[0]:
            return
        self._learn.append(block)
        self._learn_s += len(block) / 2 / self.sr
        pct = int(min(1.0, self._learn_s / LEARN_SECONDS) * 100) // 20 * 20
        if pct != self._last_pct:
            self._last_pct = pct
            if callable(self.on_learning):
                try:
                    self.on_learning(pct / 100)
                except Exception:
                    pass
        if self._learn_s >= LEARN_SECONDS:
            self._learning = True
            pcm, self._learn = b"".join(self._learn), []
            threading.Thread(target=self._finish_learning, args=(pcm,), daemon=True,
                             name="voice-id-learn").start()

    def _finish_learning(self, pcm: bytes) -> None:
        try:
            from memory.config_manager import save_plugin_config
            x = to_float(pcm)
            vp, quality = enrol_from(x, self.sr)
            thr = calibrate(x, vp, self.sr)
            save_print(vp)
            save_plugin_config("voice_id", {"enrolled": True, "on": True, "threshold": round(thr, 3),
                                            "quality": round(quality, 3), "how": "listened once",
                                            "when": time.strftime("%Y-%m-%d")})
            self.print, self.threshold = vp, thr
            self._cfg_t = 0.0
            if callable(self.on_learned):
                self.on_learned(quality)
        except Exception as e:
            print(f"[VoiceID] learning failed, will listen again: {e}")
        finally:
            self._learn_s, self._learning, self._last_pct = 0.0, False, -1

    def relearn(self) -> None:
        """Forget the voiceprint and learn it again from the next ~10 s of speech."""
        self.print = None
        self._learn, self._learn_s, self._learning, self._last_pct = [], 0.0, False, -1
        self._cfg_t = 0.0

    def _reset(self):
        self.state = self.IDLE
        self.buf, self._recheck_audio = [], []
        self.speech_s = self.since_check = 0.0
        self._verdict, self._job = None, None
