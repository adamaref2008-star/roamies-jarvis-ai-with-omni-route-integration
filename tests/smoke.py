"""Checks that need no camera, microphone, API key or network.

    python tests/smoke.py

Prints one line per check and exits non-zero if anything failed. A check whose
package isn't installed is reported as SKIP, never as a pass.
"""
from __future__ import annotations

import os
import random
import sys
import tempfile
import traceback
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
results: list = []


def check(name):
    def wrap(fn):
        try:
            fn()
            results.append("PASS")
            print("PASS", name)
        except ImportError as e:
            results.append("SKIP")
            print("SKIP", name, f"(not installed: {e.name})")
        except Exception:
            results.append("FAIL")
            print("FAIL", name)
            traceback.print_exc()
        return fn
    return wrap


@check("every Python file compiles")
def _():
    bad = []
    for path in ROOT.rglob("*.py"):
        if any(part.startswith(".") or part in ("venv", "node_modules") for part in path.relative_to(ROOT).parts):
            continue
        try:
            compile(path.read_text(encoding="utf-8-sig"), str(path), "exec")
        except SyntaxError as e:
            bad.append(f"{path.relative_to(ROOT)}:{e.lineno} {e.msg}")
    assert not bad, bad


@check("a spoken file: the question is recognised and any answer is made safe")
def _():
    from core import dossier
    assert dossier.asked("hey Jarvis, what do we know about")
    assert dossier.topic_of("Jarvis, what do we know about the Eiffel Tower?") == "the Eiffel Tower"
    for other in ("what do you know about me", "what's the weather", "what do we know about this", "open my files"):
        assert not dossier.topic_of(other), other
    text = "The tower is a wrought iron lattice in Paris. It was finished in 1889 for a world fair. It was meant to stand for twenty years."
    alone = dossier.clean(None, "Eiffel Tower", "Eiffel Tower", text)
    assert alone["cards"] and dossier.beats(alone)[0]["card"] == "hero"
    assert dossier.clean({"intro": 3, "cards": "no", "number": []}, "x") is None


@check("a spoken file is not cut off: asked twice it goes on, a sentence that breaks off is read again")
def _():
    import asyncio
    import contextlib
    import threading
    import numpy as np
    from core import debate_voice, dossier, readaloud
    from plugins import dossier as tool
    said, real = [], dossier.gather
    dossier.gather = lambda topic, *a: dossier.clean(None, topic, topic, "It is a tall iron tower in Paris, France. It was finished in 1889 for a fair.")
    media, dossier.fetch_media = dossier.fetch_media, lambda *a: None
    try:
        player = types.SimpleNamespace(dossier=said.append)
        for topic in ("the Eiffel Tower", "Eiffel tower", "Eiffel Tower in Paris"):
            tool.run({"topic": topic}, player)
        assert sum("show" in m for m in said) == 1, said
        dossier.end("the Eiffel Tower")
        tool.run({"topic": "Eiffel Tower"}, player)
        assert sum("show" in m for m in said) == 2
    finally:
        dossier.gather, dossier.fetch_media = real, media
        dossier.end("Eiffel Tower")

    words, tries = "this sentence has ten words in it and is whole", []
    sound = (np.sin(np.arange(24_000 * 4) * .2) * 6000).astype(np.int16)

    @contextlib.asynccontextmanager
    async def connect(_voice):
        class Session:
            async def send_client_content(self, **_):
                tries.append(1)

            async def receive(self):
                whole = sound if len(tries) == 3 else sound[:24_000]
                yield types.SimpleNamespace(data=whole.tobytes(), server_content=None)
                if len(tries) == 1:
                    raise ConnectionError("dropped")
                yield types.SimpleNamespace(data=None, server_content=types.SimpleNamespace(generation_complete=True, turn_complete=True))
                await asyncio.sleep(0)
        yield Session()
    kept = readaloud._connect, debate_voice.voice_of
    readaloud._connect, debate_voice.voice_of = connect, lambda who: "x"
    try:
        reader = readaloud.Reader("jarvis", [words], threading.Event(), lambda *_: None)
        reader.start()
        while not reader.lines[0].done:
            threading.Event().wait(.02)
    finally:
        readaloud._connect, debate_voice.voice_of = kept
    assert len(tries) == 3 and not reader.lines[0].failed and len(reader.lines[0].pcm) == sound.nbytes


@check("every Holo Lab experience survives random hand input and drawing")
def _():
    from PyQt6.QtGui import QImage, QPainter
    from PyQt6.QtWidgets import QApplication
    import holo
    from core import holo as hands_lib
    from gui.holo_lab import HoloLab
    app = QApplication.instance() or QApplication([])
    real_hook, errors = sys.excepthook, []
    sys.excepthook = lambda *info: errors.append(info[1])
    try:
        lab = HoloLab()
        lab.resize(960, 540)
        rng = random.Random(1)
        for cls in holo.load():
            experience = lab.experience(cls.name)
            lab.pick(experience)
            now = 10.0
            for i in range(90):
                if i % 10 == 0:
                    hands = [hands_lib.Hand(k, False, rng.random(), rng.random(), 0, [(.5, .5)] * 5,
                                            rng.choice(("point", "two", "open", "fist", "pinch")))
                             for k in "ab"[:rng.randint(0, 2)]]
                now += .033
                experience.update(hands, 16 / 9, now)
                lab.hands = hands
                lab._effects(hands)
                if i % 3 == 0:
                    image = QImage(960, 540, QImage.Format.Format_ARGB32_Premultiplied)
                    painter = QPainter(image)
                    experience.paint(painter, 960, 540, lab.palette_main() if hasattr(lab, "palette_main") else True)
                    painter.end()
        lab.close()
        app.processEvents()
    finally:
        sys.excepthook = real_hook
    assert not errors, errors[:3]


@check("the launcher survives emoji on a Windows code page")
def _():
    import shutil
    import subprocess
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(ROOT / "launcher.py", d)
        Path(d, "main.py").write_text('import sys\nsys.stdout.reconfigure(encoding="utf-8")\nprint("\\U0001F3A4 mic", flush=True)\n', encoding="utf-8")
        env = dict(os.environ, PYTHONIOENCODING="cp1252:strict")
        r = subprocess.run([sys.executable, str(Path(d, "launcher.py"))], env=env,
                           capture_output=True, timeout=60)
        assert r.returncode == 0, r.stderr.decode(errors="replace")[-600:]
        assert "mic" in Path(d, "memory", "phoenix", "app.log").read_text(encoding="utf-8")


@check("full access is off until the owner types the words")
def _():
    from PyQt6.QtCore import QSettings
    QSettings.setPath(QSettings.Format.NativeFormat, QSettings.Scope.UserScope, tempfile.mkdtemp())
    from core import confirm, fullaccess
    from plugins import full_access
    assert not fullaccess.enabled()
    ran = []
    assert "off" in full_access.run({"action": "run", "command": "echo hi"}).lower()
    assert not fullaccess.set_enabled(True, "yes") and not fullaccess.enabled()
    confirm.request("t", "Delete something", "x", run=lambda: ran.append(1))
    assert not ran, "ran without a confirmation while full access was off"
    old, fullaccess.LOG = fullaccess.LOG, Path(tempfile.mkdtemp(), "log")
    try:
        assert fullaccess.set_enabled(True, "full access") and "hi" in fullaccess.run("echo hi")
        confirm.request("t", "Delete something", "x", run=lambda: ran.append(1))
        import time
        time.sleep(.3)
        assert ran
        fullaccess.set_enabled(False)
        assert not fullaccess.enabled()
    finally:
        fullaccess.LOG = old


@check("pictures reach the model instead of being dropped")
def _():
    from PIL import Image
    from core import gemini
    parts = gemini._to_live_parts(gemini._with_images_as_parts(["look", Image.new("RGB", (32, 18))]))
    assert any("inline_data" in p for p in parts), parts


@check("plugins all load")
def _():
    from core import plugin_loader
    log: list = []
    registry = plugin_loader.discover_plugins(ROOT / "plugins", set(), logger=log.append)
    assert len(registry.get_tool_declarations()) >= 20, log
    assert any(" 0 rejected" in line for line in log), log


@check("nothing is installed without a confirmation")
def _():
    from actions import dev_agent
    from core import confirm
    ran, shown = [], []
    real_run = dev_agent.subprocess.run

    def fake_run(cmd, *a, **k):
        if "install" in cmd:
            ran.append(cmd)
        return types.SimpleNamespace(returncode=1, stdout="", stderr="")

    dev_agent.subprocess.run = fake_run
    try:
        confirm.bind(lambda title, detail: shown.append(detail), lambda: None)
        with tempfile.TemporaryDirectory() as folder:
            dev_agent._install_dependencies(["requests>=2", "--index-url=http://bad.example", "git+http://x"],
                                            Path(folder))
            assert shown and "requests" in shown[0] and "bad.example" not in shown[0] and "git+" not in shown[0]
            assert not ran, "installed before being confirmed"
    finally:
        dev_agent.subprocess.run = real_run
        confirm.bind(None, None)


@check("the phone server rejects strangers and throttles guessing")
def _():
    from fastapi.testclient import TestClient
    from dashboard.server import DashboardServer
    client = TestClient(DashboardServer().app)
    for path in ("/api/files", "/api/hive/status", "/api/hive/screen", "/api/hive/chat", "/api/hive/missions",
                 "/api/hive/holo"):
        assert client.get(path).status_code in (401, 403), path
    assert client.post("/api/command", json={"text": "hi"}).status_code == 401
    codes = [client.get("/auto-login?key=WRONGKEY").status_code for _ in range(12)]
    assert 429 in codes, codes


@check("the phone can only do the listed HoloLab actions")
def _():
    from dashboard import hive
    sent: list = []
    player = types.SimpleNamespace(open_holo=sent.append, holo_status=lambda: {"open": True})
    assert not hive.holo_control(player, "open", "Piano").startswith("!") and sent == ["piano"]
    for action, value in (("open", "realm:anything"), ("run", "x"), ("glow", "maybe"), ("save", "")):
        assert hive.holo_control(player, action, value).startswith("!"), (action, value)
    assert sent == ["piano"]
    assert len(hive.holo_info(player)["experiences"]) >= 30


print(f"\n{results.count('PASS')} passed, {results.count('FAIL')} failed, {results.count('SKIP')} skipped")
sys.exit(1 if "FAIL" in results else 0)
