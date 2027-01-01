"""ui.py — the entry point to the HUD.

Mark LVII moved the implementation into the gui/ package. This file keeps
JarvisUI — the object main.py builds and every plugin receives as `player` —
and re-exports every name ui.py has ever defined, so `from ui import X`
written against an older Mark still finds X here.
"""
from __future__ import annotations

import json
import math
import os
import platform
import random
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil

# Before any Qt import: Qt's video backend prints signed stream URLs otherwise.
os.environ.setdefault("QT_LOGGING_RULES", "qt.multimedia.*=false")

from PyQt6.QtWidgets import QApplication

from gui import hud as _gui_hud
from gui import metrics as _gui_metrics
from gui import overlays as _gui_overlays
from gui import providers_panel as _gui_providers_panel
from gui import theme as _gui_theme
from gui import widgets as _gui_widgets
from gui import window as _gui_window
from gui.window import MainWindow

# Compatibility: every top-level name the old single-file ui.py had.
for _mod in (_gui_theme, _gui_metrics, _gui_hud, _gui_widgets, _gui_overlays,
             _gui_providers_panel, _gui_window):
    for _name, _value in vars(_mod).items():
        if not _name.startswith("__") and _name not in globals():
            globals()[_name] = _value
del _mod, _name, _value


class _RootShim:
    def __init__(self, app: QApplication):
        self._app = app
    def mainloop(self):
        self._app.exec()
    def protocol(self, *_):
        pass


def _auto_ui_scale() -> float:
    """A scale for the interface from the primary screen's usable height.

    The HUD's sizes were laid out on a 1080-pixel-tall screen. Windows only
    enlarges them when the user has raised display scaling, so on a 1440p
    monitor at 100% — and even at 125% — the panels came out small enough to be
    hard to read. Measured against 900 logical pixels rather than 1080 because
    the designed sizes were on the small side even there.

    Windows only, through calls that are not DPI-virtualised — so nothing about
    the process's DPI awareness is touched before Qt sets it. Elsewhere the
    system's own scaling is trusted and this returns 1."""
    if sys.platform != "win32":
        return 1.0
    try:
        import ctypes
        user32, gdi32 = ctypes.windll.user32, ctypes.windll.gdi32
        hdc = user32.GetDC(0)
        try:
            physical_h = gdi32.GetDeviceCaps(hdc, 117)      # DESKTOPVERTRES
        finally:
            user32.ReleaseDC(0, hdc)
        percent = ctypes.windll.shcore.GetScaleFactorForDevice(0) or 100
        logical_h = physical_h * 100.0 / percent
    except Exception:
        return 1.0
    return max(1.0, min(2.0, round(logical_h / 900.0 * 20) / 20))


def _apply_ui_scale() -> None:
    """Set Qt's global scale factor. Must run before QApplication exists.

    `ui_scale` in config/api_keys.json overrides the automatic choice (0.5 to
    3); QT_SCALE_FACTOR set by the user is never overridden."""
    if QApplication.instance() is not None or os.environ.get("QT_SCALE_FACTOR"):
        return              # too late, or the user set it themselves
    try:
        from memory.config_manager import get_ui_scale
        scale = get_ui_scale() or _auto_ui_scale()
    except Exception:
        scale = _auto_ui_scale()
    if abs(scale - 1.0) > 0.01:
        os.environ["QT_SCALE_FACTOR"] = f"{scale:.2f}"


class JarvisUI:
    def __init__(self, face_path: str, size=None):
        from core import crashguard
        crashguard.install()
        _apply_ui_scale()
        self._app = QApplication.instance() or QApplication(sys.argv)
        self._app.setStyle("Fusion")
        self._win = MainWindow(face_path)
        self._win._player_ui = self        # panels that start long jobs talk back through this
        self.root = _RootShim(self._app)
        self._win.on_share_toggle = self._share_toggle
        self._win.show()
        from core import suitlink
        suitlink.attach(self)
        self._win._suit_btn.setChecked(suitlink.is_on())

    @property
    def muted(self) -> bool:
        return self._win._muted

    @muted.setter
    def muted(self, v: bool):
        if v != self._win._muted:
            self._win._toggle_mute()

    @property
    def current_file(self) -> str | None:
        return self._win._drop_zone.current_file()

    @property
    def on_text_command(self):
        return self._win.on_text_command

    @on_text_command.setter
    def on_text_command(self, cb):
        # Typed drawing requests ("draw…", "highlight…", "circle…") go straight to
        # the drawing tools; everything else to the assistant as before.
        self._win.on_text_command = self._win._wrap_text_command(cb) if cb else cb

    @property
    def on_remote_clicked(self):
        return self._win.on_remote_clicked

    @on_remote_clicked.setter
    def on_remote_clicked(self, cb):
        self._win.on_remote_clicked = cb

    @property
    def on_interrupt(self):
        return self._win.on_interrupt

    @on_interrupt.setter
    def on_interrupt(self, cb):
        self._win.on_interrupt = cb

    @property
    def on_voice_change(self):
        return self._win.on_voice_change

    @on_voice_change.setter
    def on_voice_change(self, cb):
        self._win.on_voice_change = cb

    @property
    def on_audio_device_change(self):
        return self._win.on_audio_device_change

    @on_audio_device_change.setter
    def on_audio_device_change(self, cb):
        self._win.on_audio_device_change = cb

    def show_confirm(self, title: str, detail: str) -> None:
        """Thread-safe: raise the irreversible-action gate. Called from action
        handlers running in executor threads, so it goes through a signal."""
        self._win._confirm_sig.emit(str(title)[:120], str(detail)[:300])

    def hide_confirm(self) -> None:
        """Thread-safe: take the gate down."""
        self._win._confirm_hide_sig.emit()

    @property
    def get_plugins(self):
        return self._win.get_plugins

    @get_plugins.setter
    def get_plugins(self, cb):
        self._win.get_plugins = cb

    @property
    def get_plugin_settings(self):
        return self._win.get_plugin_settings

    @get_plugin_settings.setter
    def get_plugin_settings(self, cb):
        self._win.get_plugin_settings = cb

    @property
    def on_wake_toggle(self):
        return self._win.on_wake_toggle

    @on_wake_toggle.setter
    def on_wake_toggle(self, cb):
        self._win.on_wake_toggle = cb

    @property
    def on_wake_manual(self):
        return self._win.on_wake_manual

    @on_wake_manual.setter
    def on_wake_manual(self, cb):
        self._win.on_wake_manual = cb

    @property
    def wake_get_state(self):
        return self._win.wake_get_state

    @wake_get_state.setter
    def wake_get_state(self, cb):
        self._win.wake_get_state = cb

    def set_audio_level(self, level: float) -> None:
        """Thread-safe: feed a 0.0–1.0 live audio level to the HUD waveform.
        Called from the audio threads; a plain float store is atomic under the
        GIL, so no signal/lock is needed for this cosmetic value."""
        try:
            self._win.hud.set_audio_level(level)
        except Exception:
            pass
        comp = getattr(self._win, "_companion", None)
        if comp is not None:
            try:
                comp.set_audio_level(level)
            except Exception:
                pass
        buddy = getattr(self._win, "_buddy", None)
        if buddy is not None:
            try:
                buddy.set_audio_level(level)
            except Exception:
                pass

    def glance(self, dx: float, dy: float, hold: float = 1.1) -> None:
        """Ask the avatar to look somewhere for a moment (see HoloAvatar.glance)."""
        try:
            self._win.hud.glance(dx, dy, hold)
        except Exception:
            pass

    @property
    def ptt_hold(self):
        return self._win.ptt_hold

    @ptt_hold.setter
    def ptt_hold(self, cb):
        self._win.ptt_hold = cb

    @property
    def on_push_to_talk(self):
        return self._win.on_push_to_talk

    @on_push_to_talk.setter
    def on_push_to_talk(self, cb):
        self._win.on_push_to_talk = cb

    def push_visemes(self, frames, hop: float, at: float) -> None:
        """Thread-safe: post a schedule of (level, openness, width) mouth frames
        for JARVIS's own speech. `at` is the wall-clock time the batch begins to
        sound, not the time of the call. See HudCanvas.push_visemes()."""
        try:
            self._win.hud.push_visemes(frames, hop, at)
        except Exception:
            pass
        comp = getattr(self._win, "_companion", None)
        if comp is not None:
            try:
                comp.push_visemes(frames, hop, at)
            except Exception:
                pass

    def notify_phone_connected(self) -> None:
        self._win.notify_phone_connected()

    def set_state(self, state: str):
        self._win._state_sig.emit(state)

    def write_log(self, text: str):
        self._win._log_sig.emit(text)
        try:
            from core import command_center
            command_center.feed(text)          # the Command Center's live activity
        except Exception:
            pass
        try:
            from core import suitlink
            suitlink.heard(text)               # the assistant's words, into the suit's helmet
        except Exception as e:
            print(f"[Suit] {e}")

    def show_full_access(self) -> None:
        self._win._access_sig.emit()

    def show_update(self) -> None:
        self._win._update_sig.emit()

    def open_holo(self, mode: str = "") -> None:
        """Thread-safe: open the Holo Lab ('build', 'strings') or 'close' it."""
        self._win._holo_sig.emit(str(mode or ""))

    def holo_status(self) -> dict:
        """What the Holo Lab is doing (plain values only; safe to read from another thread)."""
        lab = getattr(self._win, "_holo", None)
        if lab is None or not getattr(lab, "live", False):
            return {"open": False}
        feed = getattr(lab, "feed", None)
        return {"open": True, "experience": lab.current.name, "hands": len(lab.hands),
                "problem": str(getattr(feed, "problem", "") or ""), "glow": bool(lab.bloom.on),
                "gestures": bool(lab.gestures_on)}

    def open_command_center(self, section: str = "") -> None:
        """Thread-safe: open the Command Center, optionally at a section."""
        self._win._cc_sig.emit(str(section or ""))

    def wait_for_api_key(self):
        while not self._win._ready:
            time.sleep(0.1)

    def show_content(self, title: str, text: str):
        """Thread-safe: display content in the panel below the HUD."""
        self._win._content_sig.emit(title[:48], text[:4000])

    def show_code_job(self, job: dict) -> None:
        """Thread-safe: draw the coding agent's live progress in the panel."""
        self._win._codejob_sig.emit(dict(job))

    def show_studio(self, snapshot: dict) -> None:
        """Thread-safe: show the code being written in the Studio panel at the
        side. `snapshot` is what core/studio.py publishes."""
        self._win._studio_sig.emit(dict(snapshot))

    def show_quiz(self, topic: str, questions, grade=None) -> None:
        """Thread-safe: put an interactive quiz on the board.

        `grade(question, given)` decides each answer — the plugin supplies it so
        the marking rules live with the questions rather than being duplicated
        here. Returning None from it means "JARVIS should judge this one", which
        is how open answers and near-miss gap-fills are handled.

        Returns immediately: the user answers at their own pace and the finished
        result is delivered back through on_text_command.
        """
        self._win._quiz_sig.emit(str(topic or ""), list(questions or []), grade)

    def hide_quiz(self) -> None:
        """Thread-safe: clear any quiz currently on the board."""
        self._win._quiz_hide_sig.emit()

    def show_review(self, title: str, summary: str, findings, unclear=None) -> None:
        """Thread-safe: lay a document review into the panel below the HUD.

        `findings` is a list of {heading, detail, severity, quote, suggestion};
        severity is one of 'serious' / 'caution' / 'note' and decides colour and
        order here, so the caller supplies no styling of its own.
        """
        self._win._review_sig.emit(str(title or ""), str(summary or ""),
                                   list(findings or []), list(unclear or []))

    def apply_identity(self, name: str, user_name: str = "", ui_color: str = "",
                       voice: str = "") -> None:
        """Thread-safe: rename the assistant, recolour the HUD and/or change
        its voice, exactly as the customise panel does. Saves to config. An
        empty colour or voice leaves that setting alone."""
        self._win._identity_sig.emit(str(name or ""), str(user_name or ""),
                                     str(ui_color or ""), str(voice or ""))

    def set_hud_style(self, style: str) -> None:
        """Thread-safe: switch the centrepiece (deck, face, core, ublob, uface)."""
        self._win._hud_style_sig.emit(str(style or "deck"))

    def open_omniroute(self) -> None:
        """Thread-safe: open the OmniRoute settings window."""
        self._win._omni_sig.emit()

    def show_annotations(self, spec: dict) -> None:
        """Thread-safe: draw marks on the user's screen (gui/annotate.py).
        spec: {"monitor": {...}, "title": str, "walkthrough": bool,
               "marks": [{"rect": [l, t, w, h], "kind", "label", "step"}]}
        Rects are in core/screenview's mouse coordinates."""
        self._win._annot_sig.emit(dict(spec or {}))

    def clear_annotations(self) -> None:
        """Thread-safe: remove every mark from the screen."""
        self._win._annot_sig.emit({"clear": True})

    def annotation_step(self, delta: int = 1) -> None:
        """Thread-safe: next (+1) or previous (-1) step of a walkthrough."""
        self._win._annot_sig.emit({"step": int(delta)})

    def pick_region(self) -> None:
        """Thread-safe: let the user drag a box round part of the screen."""
        self._win._region_sig.emit()

    def karaoke_open(self, lines, on_done) -> None:
        """Thread-safe: open the Voice ID read-along; on_done(ok) is called on the Qt thread."""
        self._win._karaoke_sig.emit(list(lines), on_done)

    def karaoke_level(self, rms: float) -> None:
        """Thread-safe: feed the read-along the microphone's level (0..1 RMS)."""
        self._win._karaoke_lvl_sig.emit(float(rms))

    def hold_mic(self, closed: bool) -> None:
        """Thread-safe: mic off while scripted voices play, then back as it was."""
        self._win._hold_mic_sig.emit(bool(closed))

    def reactor_picker(self) -> None:
        """Thread-safe: show the reactor designs."""
        self._win._reactors_sig.emit()

    def suit_link(self, on: bool) -> None:
        """Thread-safe: connect or disconnect the Minecraft suit."""
        self._win._suit_sig.emit(bool(on))

    def rundown(self, data) -> None:
        """Thread-safe: show the update screen for this data (None closes it)."""
        self._win._rundown_player = self
        self._win._rundown_sig.emit(data)

    def dossier(self, msg: dict) -> None:
        """Thread-safe: one step of the spoken file (listen, think, show, picture, clip or close)."""
        self._win._rundown_player = self
        self._win._dossier_sig.emit(dict(msg))

    def takeover_fx(self, kind: str) -> None:
        """Thread-safe: play Ultron seizing JARVIS ('ultron') or JARVIS taking back ('jarvis')."""
        self._win._fx_sig.emit(str(kind))

    def pilot_visual(self, on: bool) -> None:
        """Thread-safe: show (or end) the AI's coloured cursor and its aura."""
        self._win._pilot_sig.emit(bool(on))

    def minimise_main(self) -> None:
        """Thread-safe: minimise the main window so the user's own window is in front."""
        self._win._minimise_sig.emit()

    def roamies_active(self) -> bool:
        """True while the built-in Roamies companion is on screen."""
        try:
            return bool(self._win._roamies_on())
        except Exception:
            return False

    @property
    def quiet(self) -> bool:
        """True in mini mode: answer in text, not out loud."""
        return bool(getattr(self._win, "_mini_quiet", False))

    @property
    def mini_watching(self) -> bool:
        return bool(getattr(self._win, "_mini_watching", False))

    @property
    def mini_watcher(self):
        return self._win.on_mini_watch

    @mini_watcher.setter
    def mini_watcher(self, cb) -> None:
        self._win.on_mini_watch = cb

    def mini_option(self, key: str, on: bool) -> None:
        """Thread-safe: the tiny window's speak / watch switches."""
        self._win._mini_opt_sig.emit(str(key), bool(on))

    def caption(self, kind: str, text: str) -> None:
        """Thread-safe: the reply's words as they are being spoken."""
        self._win._caption_sig.emit(str(kind), str(text))

    def debate(self, question: str, forced: bool = False) -> None:
        """Thread-safe: let the assistants weigh in on a question."""
        self._win._debate_sig.emit(str(question), bool(forced))

    def show_tutor(self) -> None:
        """Thread-safe: open (or refresh) the language learning window."""
        self._win._tutor_sig.emit()

    def live_notes(self, action: str, text: str = "") -> None:
        """Thread-safe: start, check, stop or save the live notes, or pass on what was heard."""
        self._win._notes_sig.emit(str(action), str(text))

    def video_study(self, action: str, text: str = "") -> None:
        """Thread-safe: the video notes window."""
        self._win._video_sig.emit(str(action), str(text))

    def debate_changed(self) -> None:
        self._win._debate_state_sig.emit()

    def mini(self, mode: str) -> None:
        """Thread-safe: full window, small chat box or bubble."""
        self._win._mini_sig.emit(str(mode))

    def avoid_rects(self, rects: list) -> None:
        self._win._avoid_sig.emit(list(rects))

    def roamies(self, cmd: dict) -> None:
        """Thread-safe: drive the built-in Roamies companion (gui/roamies_host.py).
        {"draw": {"beats": [...]}} | {"clear": True} | {"look": "jarvis"} | {"show": bool}"""
        self._win._roamies_sig.emit(dict(cmd or {}))

    def show_buddy(self, on: bool = True) -> None:
        """Thread-safe: show or hide the Roamies companion beside the cursor."""
        self._win._roamies_sig.emit({"show": bool(on)})

    def sync_dock(self) -> None:
        """Thread-safe: refresh the dock's SHARE / ULTRON / BLOB buttons."""
        self._win._dock_sync_sig.emit()

    def show_explanation(self, spec: dict) -> None:
        """Thread-safe: put floating explanation cards on the screen.

        `spec` keys, all optional: title, caption, timeline
        [{"label", "note"}], photo_path, photo_caption, shape
        (sphere | torus | cube | pyramid | helix | disk), shape_label.
        See gui/explain.py. Replaces whatever cards are already showing.
        """
        self._win._explain_sig.emit(dict(spec or {}))

    def hide_explanation(self) -> None:
        """Thread-safe: close every explanation card."""
        self._win._explain_sig.emit({"close": True})

    def prompt_reconfig(self):
        """Thread-safe: show the API key setup overlay (e.g. after an auth error)."""
        self._win._ready = False
        self._win._reconfig_sig.emit()

    def _share_toggle(self, start: bool) -> None:
        """SHARE SCREEN button / F6. Runs the screen_share plugin's own entry
        point, so the button and the voice command can never disagree."""
        try:
            from plugins import screen_share
            msg = screen_share.run({"action": "start" if start else "stop"}, self)
            self.write_log(f"SYS: {msg}")
        except Exception as e:
            self.write_log(f"ERR: screen share — {e}")

    def show_companion(self, on: bool = True) -> None:
        """Thread-safe: show or hide the small floating JARVIS (screen share)."""
        self._win._companion_sig.emit(bool(on))

    def companion_say(self, caption: str = "", status: str = "") -> None:
        """Thread-safe: put a line of text and/or a status word on the companion."""
        self._win._companion_cap_sig.emit(str(status or "")[:24], str(caption or "")[:400])

    def companion_speaking(self) -> bool:
        """True while the companion's mouth schedule is still playing."""
        comp = getattr(self._win, "_companion", None)
        try:
            return bool(comp is not None and comp.is_speaking())
        except Exception:
            return False

    @property
    def on_companion_stop(self):
        return self._win.on_companion_stop

    @on_companion_stop.setter
    def on_companion_stop(self, cb):
        self._win.on_companion_stop = cb

    def show_camera_frame(self, img_bytes: bytes):
        """Thread-safe: show a webcam frame in the small overlay (screen captures)."""
        self._win._camera_sig.emit(img_bytes)

    def show_video(self, source: str, title: str = "", muted: bool = True,
                   audio_source: str = "") -> None:
        """Thread-safe: play a video where the avatar normally is.

        `source` is a local path or a direct media URL. `audio_source` is for
        the case where the sound arrives as its own stream — YouTube serves no
        combined format any more — and when it is given the two are played
        together and kept in step.

        Muted by default, and that is a decision rather than a default: a
        soundtrack talking over JARVIS is the one way this could make the
        assistant worse. The user turns sound on from the header button or by
        asking, and closes it the same two ways.
        """
        self._win._video_open_sig.emit(str(source or ""), str(title or ""),
                                       bool(muted), str(audio_source or ""))

    def show_image(self, path: str, title: str = "") -> None:
        """Thread-safe: put a still picture where the avatar normally is.

        The same surface the video uses, so a picture, a video and the live
        camera can never be on screen at once — and `stop_video()` closes a
        picture too, which is why "close it" needed nothing new.

        `generate_image` has been calling this method by name since it was
        written, against the possibility that it would one day exist. It does
        now, so a picture JARVIS draws appears on the HUD instead of only in a
        folder.
        """
        self._win._image_open_sig.emit(str(path or ""), str(title or ""))

    def stop_video(self) -> None:
        """Thread-safe: close the video and give the HUD back to the avatar."""
        self._win._video_close_sig.emit()

    def set_video_muted(self, muted: bool) -> None:
        """Thread-safe: silence or unsilence whatever is playing."""
        self._win._video_mute_sig.emit(bool(muted))

    def video_is_playing(self) -> bool:
        return bool(self._win.video_is_playing())

    def seek_video(self, seconds: float, relative: bool = True) -> None:
        """Thread-safe: move the video on the display — by `seconds` (negative is
        back) when relative, or to `seconds` from the start."""
        self._win._video_seek_sig.emit(float(seconds), bool(relative))

    def pause_video(self, paused: bool = True) -> None:
        """Thread-safe: pause or resume the video on the display."""
        self._win._video_pause_sig.emit(bool(paused))

    def video_state(self) -> dict:
        """kind ('video' | 'image' | ''), position, duration (seconds), paused."""
        try:
            return dict(self._win.video_state())
        except Exception:
            return {}

    def start_camera_stream(self) -> None:
        """Thread-safe: start live camera feed in the full HUD area."""
        self._win.start_camera_stream()

    def stop_camera_stream(self) -> None:
        """Thread-safe: stop the live camera feed."""
        self._win.stop_camera_stream()

    @property
    def assistant_name(self) -> str:
        return self._win._assistant_name

    def start_speaking(self):
        self.set_state("SPEAKING")

    def stop_speaking(self):
        if not self.muted:
            self.set_state("LISTENING")