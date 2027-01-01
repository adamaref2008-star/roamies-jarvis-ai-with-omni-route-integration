"""gui/window.py — MainWindow — lays the HUD out and owns every signal the rest of the app talks to.

Split out of ui.py in Mark LVII; behaviour unchanged."""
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

from PyQt6.QtCore import (
    QEasingCurve, QLineF, QMimeData, QObject, QParallelAnimationGroup, QPointF,
    QPoint, QPropertyAnimation, QRect, QRectF, QSize, QSizeF, Qt, QTimer,
    QUrl, pyqtSignal,
)
from PyQt6.QtGui import (
    QBrush, QColor, QConicalGradient, QDragEnterEvent, QDropEvent, QFont,
    QFontDatabase, QKeySequence, QLinearGradient, QPainter, QPainterPath,
    QPen, QPixmap, QRadialGradient, QShortcut,
)
from PyQt6.QtWidgets import (
    QApplication, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QMainWindow, QPushButton, QScrollArea, QSizePolicy, QSplitter,
    QGraphicsScene, QGraphicsView, QGraphicsPixmapItem,
    QStackedWidget, QTextEdit, QVBoxLayout, QWidget, QProgressBar, QSlider,
)

from gui.studio import StudioPanel
from gui.theme import (
    API_FILE,
    APP_PROTOCOL,
    APP_VERSION,
    C,
    CONFIG_DIR,
    DEFAULT_UI_COLOR,
    HAVE_VIDEO,
    QAudioOutput,
    QGraphicsVideoItem,
    QMediaPlayer,
    _DEFAULT_H,
    _DEFAULT_W,
    _LEFT_W,
    _MIN_H,
    _MIN_W,
    _OS,
    _RIGHT_W,
    _read_full_config,
    apply_ui_accent,
    current_palette,
    retheme_all_widgets,
)
from gui.metrics import (
    _metrics,
)
from gui.hud import (
    HudCanvas,
)
from gui.widgets import (
    FileDropZone,
    LogWidget,
    MetricBar,
    _CameraPreview,
    _FILE_ICONS,
    _file_category,
    _fmt_size,
)
from gui.overlays import (
    AudioDeviceOverlay,
    ClipboardPanel,
    ConfirmBanner,
    CustomizeOverlay,
    MemoryOverlay,
    PluginManagerOverlay,
    PluginSettingsOverlay,
    RemoteKeyOverlay,
    SetupOverlay,
)
from gui.providers_panel import (
    ProvidersOverlay,
)

from PyQt6.QtWidgets import QGridLayout

from gui.style import DISPLAY_CSS, btn_css, hud_font, px_font, scroll_css
from gui.look import LOOK, AppearanceOverlay, Dock, DockButton, HudRoot, connector
from gui.overlays import _framed as _hud_framed
_hud_framed(AppearanceOverlay)
from gui.widgets import (AppTiles, ArcLogo, CommandFrame, DataRow, HeaderBar,
                         HoloPanel, IconButton, PanelText, RingGauge, RoutineRow, Sparkline,
                         StateChip, StatusStrip, TaskRow)


class _CaptureGuard(QObject):
    """Marks each of the app's top-level windows 'exclude from capture' as it is
    shown (core/frontwin.py). Off with "hide_self_from_capture": false in config."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._done: set[int] = set()
        try:
            from memory.config_manager import load_api_keys
            self.on = load_api_keys().get("hide_self_from_capture", True) is not False
        except Exception:
            self.on = True

    def eventFilter(self, obj, ev):
        try:
            from PyQt6.QtCore import QEvent
            if self.on and ev.type() == QEvent.Type.Show and getattr(obj, "isWindow", None) \
                    and obj.isWidgetType() and obj.isWindow():
                wid = int(obj.winId())
                if wid not in self._done:
                    from core import frontwin
                    if frontwin.exclude_from_capture(wid):
                        self._done.add(wid)
        except Exception:
            pass
        return False


class MainWindow(QMainWindow):
    _log_sig        = pyqtSignal(str)
    _mini_sig       = pyqtSignal(str)          # "full" | "small" | "bubble"
    _avoid_sig      = pyqtSignal(list)         # rectangles about to be drawn on
    _debate_sig     = pyqtSignal(str, bool)    # question, asked for on purpose
    _debate_done_sig = pyqtSignal(object, bool)
    _debate_state_sig = pyqtSignal()
    _tutor_sig = pyqtSignal()
    _notes_sig = pyqtSignal(str, str)
    _video_sig = pyqtSignal(str, str)
    _caption_sig    = pyqtSignal(str, str)     # spoken words for the companion
    _mini_opt_sig   = pyqtSignal(str, bool)    # tiny window: "speak" | "watch"
    _state_sig      = pyqtSignal(str)
    _content_sig    = pyqtSignal(str, str)   # (title, text) — thread-safe content display
    _codejob_sig    = pyqtSignal(object)     # dev_agent job state — live coding panel
    _studio_sig     = pyqtSignal(object)     # Studio: the code being written, shown at the side
    _reconfig_sig   = pyqtSignal()           # trigger setup overlay from any thread
    _camera_sig     = pyqtSignal(bytes)      # show camera frame preview (small overlay)
    _companion_sig  = pyqtSignal(bool)       # screen share: show / hide the floating companion
    _companion_cap_sig = pyqtSignal(str, str)  # (status, caption) for the companion
    _cam_stream_sig = pyqtSignal(bool)       # True=start live stream, False=stop
    _cam_frame_sig  = pyqtSignal(bytes)      # live camera frame → HUD area
    _apps_sig       = pyqtSignal(list)       # Deck: the open apps, looked up off the UI thread
    _video_open_sig  = pyqtSignal(str, str, bool, str)  # video, title, muted, audio
    _image_open_sig  = pyqtSignal(str, str)   # still picture on the HUD: path, title
    _wake_btns_sig   = pyqtSignal()          # wake state resolved off-thread
    _video_close_sig = pyqtSignal()
    _video_mute_sig  = pyqtSignal(bool)
    _video_seek_sig  = pyqtSignal(float, bool)          # seconds, relative
    _video_pause_sig = pyqtSignal(bool)
    _clipboard_sig  = pyqtSignal(str)        # clipboard text changed (thread-safe)
    _confirm_sig    = pyqtSignal(str, str)   # (title, detail) — irreversible-action gate
    _confirm_hide_sig = pyqtSignal()
    _wake_dl_sig    = pyqtSignal(bool, str)  # wake-word install finished (ok, message)
    _quiz_sig       = pyqtSignal(str, object, object)  # (topic, questions, grader)
    _quiz_hide_sig  = pyqtSignal()
    _review_sig     = pyqtSignal(str, str, object, object)  # document review payload
    _explain_sig    = pyqtSignal(object)     # floating explanation cards (gui/explain.py)
    _identity_sig   = pyqtSignal(str, str, str, str)  # name, user, colour, voice — plugin-driven persona switch
    _hud_style_sig  = pyqtSignal(str)        # Ultron: switch the centrepiece from any thread
    _omni_sig       = pyqtSignal()           # open the OmniRoute settings
    _dock_sync_sig  = pyqtSignal()           # refresh the SHARE / ULTRON buttons
    _hold_mic_sig   = pyqtSignal(bool)       # scripted voices are playing
    _buddy_sig      = pyqtSignal(bool)       # Roamie buddy beside the cursor: on / off
    _annot_sig      = pyqtSignal(object)     # screen annotations: spec, {"clear"} or {"step": n}
    _region_sig     = pyqtSignal()           # "ask about an area": open the region picker
    _karaoke_sig    = pyqtSignal(object, object)   # Voice ID read-along: (lines, done callback)
    _karaoke_lvl_sig = pyqtSignal(float)           # mic level for the read-along
    _roamies_sig    = pyqtSignal(object)     # Roamies: {"draw": spec} | {"clear"} | {"look": ...} | {"show": bool}
    _minimise_sig   = pyqtSignal()           # step aside so the user's own window is in front
    _pilot_sig      = pyqtSignal(bool)       # the AI has the mouse: coloured cursor + aura
    _reactors_sig   = pyqtSignal()           # open the reactor designs
    _suit_sig       = pyqtSignal(bool)       # connect or disconnect the Minecraft suit
    _dossier_sig    = pyqtSignal(object)     # the spoken file on a subject: one step of it
    _rundown_sig    = pyqtSignal(object)     # "give me an update": the data, or None to close
    _fx_sig         = pyqtSignal(str)        # the takeover scene: "ultron" seizes / "jarvis" takes back
    _cc_sig         = pyqtSignal(str)        # open the Command Center at a section
    _update_sig     = pyqtSignal()           # the update screen
    _access_sig     = pyqtSignal()           # the full-access warning
    _holo_sig       = pyqtSignal(str)        # Holo Lab: "build" / "strings" / "close"

    def __init__(self, face_path: str):
        super().__init__()
        self._face_path = face_path

        try:                                        # Great Sage was removed
            from plugins.persona import migrate
            migrate()
        except Exception as e:
            print(f"[Persona] {e}")

        # Load customization from config
        _cfg = _read_full_config()
        self._assistant_name: str = (_cfg.get("assistant_name") or "JARVIS").strip()
        _display = self._assistant_name.upper()

        # Apply the saved UI colour BEFORE panels/stylesheets are built
        _ui_color = (_cfg.get("ui_color") or "").strip()
        if _ui_color and _ui_color.lower() != DEFAULT_UI_COLOR:
            apply_ui_accent(_ui_color)

        self.setWindowTitle(f"{_display} — {APP_VERSION}")
        self.setMinimumSize(_MIN_W, _MIN_H)
        self.resize(_DEFAULT_W, _DEFAULT_H)

        screen = QApplication.primaryScreen().availableGeometry()
        self.move(
            (screen.width()  - _DEFAULT_W) // 2,
            (screen.height() - _DEFAULT_H) // 2,
        )

        self.on_text_command   = None
        self.on_remote_clicked = None   # callable: () -> (url, key) | None
        self.on_interrupt      = None   # callable: () -> None — stop JARVIS mid-speech
        self.on_voice_change   = None   # callable: () -> None — rebuild session with new voice
        self.on_audio_device_change = None  # callable: () -> None — reopen audio streams
        self._confirm_overlay  = None   # live ConfirmBanner, if one is on screen
        self.get_plugins       = None   # callable: () -> list[dict], set by JarvisLive
        self.get_plugin_settings = None # callable: () -> list[dict] settings schemas, set by JarvisLive
        self.tool_runner       = None   # callable: (name, params) -> str, set by JarvisLive
        self.say_cb            = None   # callable: (instruction) -> None, set by JarvisLive
        self._omni_panel       = None
        self.on_wake_toggle    = None   # callable: (enable: bool) -> str, set by JarvisLive
        self.on_wake_manual    = None   # callable: () -> None — manual sleep/wake
        self.on_push_to_talk   = None   # callable: (enable: bool) -> str scope
        self.ptt_hold          = None   # callable: (held: bool) -> None — windowed chord
        self.wake_get_state    = None   # callable: () -> dict {enabled, awake, ready}
        self._muted            = False
        self._current_file: str | None = None
        self._remote_overlay: RemoteKeyOverlay | None = None
        self._customize_overlay: CustomizeOverlay | None = None

        # Mark 58: the window's ground is painted (gui/look.HudRoot) and
        # every panel on it is transparent, so the whole window is one scene.
        central = HudRoot()
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_header())

        body = QHBoxLayout()
        body.setContentsMargins(10, 10, 10, 10)
        body.setSpacing(10)

        self._left_panel = self._build_left_panel()
        body.addWidget(self._left_panel, stretch=0)

        # Center column: HUD + resizable content panel via QSplitter
        self.hud = HudCanvas(face_path, _display)
        self.hud.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._content_panel = self._build_content_panel()
        self._quiz_panel = self._build_quiz_panel()

        # Live camera container — replaces HUD when camera stream is active
        _cam_cont = QWidget()
        _cam_cont.setStyleSheet("background: #000308;")
        _cam_v = QVBoxLayout(_cam_cont)
        _cam_v.setContentsMargins(0, 0, 0, 0)
        _cam_v.setSpacing(0)
        _cam_hdr = QHBoxLayout()
        _cam_hdr.setContentsMargins(8, 5, 8, 5)
        _cam_title = QLabel("◈  CAMERA FEED")
        _cam_title.setFont(hud_font(8, QFont.Weight.Bold))
        _cam_title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        _cam_hdr.addWidget(_cam_title)
        _cam_hdr.addStretch()
        _cam_x = QPushButton("✕  CLOSE")
        _cam_x.setFont(hud_font(8, QFont.Weight.Bold))
        _cam_x.setCursor(Qt.CursorShape.PointingHandCursor)
        _cam_x.setStyleSheet(f"""
            QPushButton {{
                color: {C.TEXT_DIM}; background: transparent;
                border: none; padding: 2px 6px;
            }}
            QPushButton:hover {{ color: {C.PRI}; }}
        """)
        _cam_x.clicked.connect(self.stop_camera_stream)
        _cam_hdr.addWidget(_cam_x)
        _cam_v.addLayout(_cam_hdr)
        self._cam_live_lbl = QLabel()
        self._cam_live_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._cam_live_lbl.setStyleSheet("background: transparent;")
        self._cam_live_lbl.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        _cam_v.addWidget(self._cam_live_lbl, stretch=1)

        # ── Video surface ────────────────────────────────────────────────
        # Built exactly like the camera page above and stacked beside it,
        # because it is the same idea: something takes the centre of the HUD
        # for a while and then gives it back. Sharing the stack rather than
        # inventing a second mechanism means the avatar, the camera and a video
        # can never be on screen at once.
        self._video_split = False        # is the sound a separate stream?
        self._video_auto_muted = False   # did JARVIS close the mic, or the user?
        # A plain flag rather than reading the widget. video_is_playing() is
        # called from plugin threads, and reading a widget's state from one is
        # not something to rely on; an attribute is.
        self._video_on = False
        self._video_cont = QWidget()
        self._video_cont.setStyleSheet(f"background: {C.BG};")
        _vid_v = QVBoxLayout(self._video_cont)
        _vid_v.setContentsMargins(8, 6, 8, 8)
        _vid_v.setSpacing(4)

        _vid_hdr = QHBoxLayout()
        self._video_title = QLabel("▶  VIDEO")
        self._video_title.setFont(hud_font(9, QFont.Weight.Bold))
        self._video_title.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        _vid_hdr.addWidget(self._video_title)
        _vid_hdr.addStretch()

        def _vid_btn(text: str) -> QPushButton:
            b = QPushButton(text)
            b.setFont(hud_font(8, QFont.Weight.Bold))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(f"""
                QPushButton {{
                    color: {C.TEXT_DIM}; background: transparent;
                    border: none; padding: 2px 6px;
                }}
                QPushButton:hover {{ color: {C.PRI}; }}
            """)
            return b

        # Muted is the default and the button says so, because a soundtrack
        # talking over JARVIS is the one way this feature could make the
        # assistant worse rather than better.
        self._video_mute_btn = _vid_btn("🔇  SOUND OFF")
        self._video_mute_btn.clicked.connect(self._toggle_video_mute)
        _vid_hdr.addWidget(self._video_mute_btn)

        _vid_x = _vid_btn("✕  CLOSE")
        _vid_x.clicked.connect(self.stop_video)
        _vid_hdr.addWidget(_vid_x)
        _vid_v.addLayout(_vid_hdr)

        # A GRAPHICS ITEM, NOT A QVideoWidget.
        #
        # QVideoWidget gets a native window of its own, and a native window
        # is painted by the compositor above every ordinary widget that
        # shares the screen with it — so the settings drawer opened
        # *underneath* the video and raise_() could not help, because the
        # two are not in the same painting order at all. A video item drawn
        # into a QGraphicsView goes through Qt's own painter like any other
        # widget, and anything laid over it stays over it.
        #
        # The surface is built whether or not Qt can play video, because a
        # STILL PICTURE needs a scene and a view and nothing else. A Qt
        # install without the multimedia plugins can still put a photo where
        # the avatar sits, and `generate_image` has been looking for somewhere
        # to show its own output since Mark LV.
        self._video_scene = QGraphicsScene(self)
        self._image_item = QGraphicsPixmapItem()
        self._image_item.setTransformationMode(
            Qt.TransformationMode.SmoothTransformation)
        self._image_item.setVisible(False)
        self._video_scene.addItem(self._image_item)
        self._video_widget = QGraphicsView(self._video_scene)
        self._video_widget.setStyleSheet("background: #000; border: none;")
        self._video_widget.setFrameShape(QGraphicsView.Shape.NoFrame)
        self._video_widget.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._video_widget.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._video_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        _vid_v.addWidget(self._video_widget, stretch=1)

        if HAVE_VIDEO:
            self._video_item = QGraphicsVideoItem()
            self._video_scene.addItem(self._video_item)

            self._video_audio = QAudioOutput()
            self._video_audio.setMuted(True)
            self._video_player = QMediaPlayer()
            self._video_player.setVideoOutput(self._video_item)
            # Keep the picture filling the view as the window is resized.
            self._video_item.nativeSizeChanged.connect(self._fit_video)
            self._video_player.setAudioOutput(self._video_audio)
            self._video_player.errorOccurred.connect(self._on_video_error)
            # Where the video is, kept on the Qt thread so video_state() can be
            # read from any thread without touching the player.
            self._video_player.positionChanged.connect(self._on_video_position)
            self._video_player.durationChanged.connect(self._on_video_duration)
            self._video_player.playbackStateChanged.connect(self._on_video_playback)

            # A SECOND player, for sound that arrives separately.
            #
            # YouTube no longer serves a single stream carrying both picture and
            # sound — not for new uploads and not for old ones; checked against
            # three videos including the oldest on the site, and every one of
            # them offered zero combined formats. Picture and sound are two
            # URLs, so they are two players, started together and nudged back
            # into line by the timer below.
            #
            # A local file or a direct video URL still uses the first player
            # alone: one stream, one player, nothing to synchronise.
            self._video_sound = QMediaPlayer()
            self._video_sound_out = QAudioOutput()
            self._video_sound_out.setMuted(True)
            self._video_sound.setAudioOutput(self._video_sound_out)

            self._video_sync = QTimer(self)
            self._video_sync.setInterval(1000)
            self._video_sync.timeout.connect(self._sync_video_sound)
        else:
            # Pictures still work; only the moving ones are missing, and the
            # open path says so when one is actually asked for.
            self._video_item = None
            self._video_player = None
            self._video_audio = None
            self._video_sound = None
            self._video_sound_out = None
            self._video_sync = None

        # Stack: 0 = animated HUD, 1 = live camera, 2 = video
        self._hud_cam_stack = QStackedWidget()
        self._hud_cam_stack.addWidget(self.hud)
        self._hud_cam_stack.addWidget(_cam_cont)
        self._hud_cam_stack.addWidget(self._video_cont)

        self._center_split = QSplitter(Qt.Orientation.Vertical)
        self._center_split.setHandleWidth(10)
        self._center_split.setStyleSheet(f"""
            QSplitter::handle {{ background: transparent; }}
            QSplitter::handle:hover {{ background: {C.PRI_GHO}; }}
        """)
        self._center_split.addWidget(self._hud_cam_stack)
        self._center_split.addWidget(self._content_panel)
        self._center_split.addWidget(self._quiz_panel)
        self._center_split.setStretchFactor(0, 3)
        self._center_split.setStretchFactor(1, 1)
        self._center_split.setCollapsible(0, False)
        self._center_split.splitterMoved.connect(lambda *_a: self._update_connectors())
        self._hud_cam_stack.currentChanged.connect(lambda *_a: self._update_connectors())
        body.addWidget(self._center_split, stretch=5)

        # The Studio: what is being written, beside the HUD. Hidden until a tool
        # starts writing code (core/studio.py), and it gives the room back when
        # it is closed.
        self._studio_panel = StudioPanel()
        self._studio_panel.hide()
        self._studio_panel.closed.connect(self._on_studio_closed)
        self._studio_hid_left = False
        body.addWidget(self._studio_panel, stretch=0)

        self._right_panel = self._build_right_panel()
        body.addWidget(self._right_panel, stretch=0)

        root.addLayout(body, stretch=1)
        root.addWidget(self._build_footer())

        # Quick-access drawer (floating overlay, built after central widget layout is done)
        self._quick_drawer = self._build_quick_drawer()
        self._ctrl_drawer = self._build_controls_drawer()
        self._warm_wake_state()
        self._update_autostart_btn(self._check_autostart())
        from memory.config_manager import get_brief_enabled as _gbe
        self._update_brief_btn(_gbe())

        self._log._ai_name_lc = self._assistant_name.lower()

        self._clock_tmr = QTimer(self)
        self._clock_tmr.timeout.connect(self._tick_clock)
        self._clock_tmr.start(1000)
        self._tick_clock()

        # Metric update timer
        self._metric_tmr = QTimer(self)
        self._metric_tmr.timeout.connect(self._update_metrics)
        self._metric_tmr.start(2000)
        self._update_metrics()

        # Mark 58: the open apps, every 3 s, looked up on a worker thread and
        # handed back by signal.
        self._apps_sig.connect(self._show_apps)
        self._apps_busy = False
        self._apps_tmr = QTimer(self)
        self._apps_tmr.timeout.connect(self._poll_apps)
        if _OS == "Windows":
            self._apps_tmr.start(3000)
            QTimer.singleShot(1500, self._poll_apps)

        self._log_sig.connect(self._log.append_log)
        self._state_sig.connect(self._apply_state)
        self._content_sig.connect(self._show_content)
        self._explain_sig.connect(self._show_explain)
        self._identity_sig.connect(self._apply_name_update)
        self._hud_style_sig.connect(self._set_hud_style)
        self._omni_sig.connect(self._open_omniroute)
        self._dock_sync_sig.connect(self._sync_dock)
        self._hold_mic_sig.connect(self._debate_mic)
        self._buddy = None
        self._roamies = None                    # gui/roamies_host.RoamiesHost when WebEngine is installed
        self._roamies_sig.connect(self._on_roamies_cmd)
        self._karaoke = None
        self._karaoke_sig.connect(self._open_karaoke)
        self._karaoke_lvl_sig.connect(lambda v: self._karaoke is not None and self._karaoke.feed_level(v))
        self._buddy_sig.connect(self._set_buddy)
        self._annot = None
        self._picker = None
        self._ushell = None                     # Ultron's own interface (gui/ultron_shell.py)
        self._minimise_sig.connect(self.showMinimized)
        self._aura = None
        self._pilot_sig.connect(self._pilot_visual)
        self._fx = None
        self._fx_sig.connect(self._play_takeover_fx)
        self._rundown_sig.connect(self._show_rundown)
        self._dossier = None
        self._dossier_sig.connect(self._on_dossier)
        self._reactors_sig.connect(self._open_reactors)
        self._reactors = None
        self._suit_sig.connect(self._set_suit)
        self._suit_panel = None
        self._rundown, self._rundown_player = None, None
        self._cc_sig.connect(self._open_command_center)
        self._holo_sig.connect(self._open_holo)
        self._update_sig.connect(self._open_update)
        try:                                        # a Stop button whenever Game Pilot plays
            from gui.game_bar import GameBar
            self._game_bar = GameBar(self._open_game_pilot)
        except Exception as e:
            print(f"[GameBar] unavailable: {e}")
        self._access_sig.connect(self._open_full_access)
        self._holo = None
        self._cc = None
        sc_cc = QShortcut(QKeySequence("F9"), self)
        sc_cc.setContext(Qt.ShortcutContext.ApplicationShortcut)
        sc_cc.activated.connect(lambda: self._open_command_center(""))
        try:
            from core import pilot_cursor
            pilot_cursor.recover_after_crash()      # a run that died while piloting
        except Exception:
            pass
        # Every window of ours stays out of screenshots and the live share, so the
        # assistant explains the user's screen, never its own interface (Windows).
        self._capture_guard = _CaptureGuard(self)
        QApplication.instance().installEventFilter(self._capture_guard)
        self._log_sig.connect(self._shell_from_log)
        self._mini_sig.connect(self._set_size_mode)
        self._avoid_sig.connect(self._mini_avoid)
        self._mini_opt_sig.connect(self._set_mini_option)
        self._captioned = False
        self._caption_sig.connect(self._on_caption)
        self._debate_view = None
        self._debate_sig.connect(self._start_debate)
        self._debate_done_sig.connect(self._show_debate)
        self._debate_state_sig.connect(self._sync_debate_btn)
        self._tutor = None
        self._tutor_sig.connect(self._show_tutor)
        self._notes = None
        self._notes_sig.connect(self._on_notes)
        self._video_notes = None
        self._video_sig.connect(self._on_video)
        self._setup_mini()
        self.centralWidget().installEventFilter(self)
        self._annot_sig.connect(self._on_annot)
        self._region_sig.connect(self._pick_region)
        sc_area = QShortcut(QKeySequence("Ctrl+Shift+A"), self)
        sc_area.activated.connect(self._pick_region)
        self._log_sig.connect(self._buddy_from_log)
        sc_buddy = QShortcut(QKeySequence("F8"), self)
        sc_buddy.activated.connect(self._f8_buddy)
        sc_ask = QShortcut(QKeySequence("Ctrl+Shift+Space"), self)
        sc_ask.activated.connect(self._open_ask_beside_cursor)
        try:
            from memory.config_manager import get_plugin_config
            if get_plugin_config("roamie").get("on", True):
                QTimer.singleShot(2500, lambda: self._set_buddy(True))
        except Exception:
            pass
        self._codejob_sig.connect(self._show_code_job)
        self._studio_sig.connect(self._show_studio)
        self._reconfig_sig.connect(self._show_setup)
        self._camera_sig.connect(self._show_camera_frame)
        self._companion = None
        self._sharing = False
        self.on_companion_stop = None          # set by the screen_share plugin
        self.on_share_toggle = None            # set by JarvisUI: cb(start: bool)
        self._companion_sig.connect(self._on_companion_toggle)
        self._companion_cap_sig.connect(self._on_companion_caption)
        self._confirm_sig.connect(self._show_confirm_banner)
        self._confirm_hide_sig.connect(self._hide_confirm_banner)
        self._cam_stream_sig.connect(self._on_cam_stream)
        self._cam_frame_sig.connect(self._on_cam_frame)
        self._wake_btns_sig.connect(self._refresh_wake_btns)
        self._video_open_sig.connect(self._on_video_open)
        self._image_open_sig.connect(self._on_image_open)
        self._video_close_sig.connect(self._on_video_close)
        self._video_mute_sig.connect(self._on_video_mute)
        self._video_seek_sig.connect(self._on_video_seek)
        self._video_pause_sig.connect(self._on_video_pause)
        self._clipboard_sig.connect(self._show_clipboard_panel)
        self._wake_dl_sig.connect(self._on_wake_install_done)
        self._quiz_sig.connect(self._show_quiz)
        self._quiz_hide_sig.connect(self._hide_quiz)
        self._review_sig.connect(self._show_review)
        self._cam_stop = threading.Event()

        # Camera preview overlay (child of central widget, positioned in resizeEvent)
        self._cam_preview = _CameraPreview(self.centralWidget())

        # Clipboard panel (child of central widget, bottom-center)
        self._clipboard_panel = ClipboardPanel(self.centralWidget())
        self._clipboard_panel.action_requested.connect(self._on_clipboard_action)
        QApplication.clipboard().dataChanged.connect(self._on_clipboard_changed)

        # What covers the window while a plugin holds the input lock
        # (core/inputlock) - Face Lock until it has seen the owner.
        from gui.lock_screen import LockScreen
        self._lock_screen = LockScreen(self.centralWidget())

        self._overlay: SetupOverlay | None = None
        self._ready = self._check_config()
        if not self._ready:
            self._show_setup()

        sc_mute = QShortcut(QKeySequence("F4"), self)
        sc_mute.activated.connect(self._toggle_mute)
        sc_full = QShortcut(QKeySequence("F11"), self)
        sc_full.activated.connect(self._toggle_fullscreen)
        sc_studio = QShortcut(QKeySequence("F6"), self)
        sc_studio.activated.connect(self._toggle_studio)
        sc_intr = QShortcut(QKeySequence("Escape"), self)
        sc_intr.activated.connect(self._do_interrupt)

        # Mark 58: the start-up build, and the lines from the panels to the core.
        self._appearance_overlay = None
        LOOK.on_change(lambda _k: self._on_look_changed(_k))
        QTimer.singleShot(0, self._update_connectors)
        QTimer.singleShot(250, self._start_boot)

    def _toggle_share(self) -> None:
        """The SHARE SCREEN button / F6: start or stop the live screen share."""
        cb = self.on_share_toggle
        if cb is None:
            self._log.append_log("SYS: Screen share is not available yet.")
            return
        try:
            cb(not self._sharing)
        except Exception as e:
            self._log.append_log(f"ERR: screen share — {e}")

    def _style_share_btn(self) -> None:
        btn = getattr(self, "_share_btn", None)
        if btn is None:
            return
        if self._sharing:
            btn.set_look("screen", "STOP SHARING", "MUTED_C")
        else:
            btn.set_look("screen", "SHARE SCREEN", "PRI")

    def _on_companion_toggle(self, on: bool) -> None:
        """Qt thread: create the floating companion on first use, show or hide it."""
        self._sharing = bool(on)
        self._style_share_btn()
        self._sync_dock()
        if self._ushell is not None:
            self._ushell.vision = self._sharing
        try:
            if on:
                if self._companion is None:
                    from gui.companion import CompanionWindow
                    self._companion = CompanionWindow(self._assistant_name)
                    self._companion.stop_requested.connect(self._on_companion_x)
                    self._companion.asked.connect(self._on_companion_asked)
                self._companion.start()
            elif self._companion is not None:
                self._companion.stop()
        except Exception as e:
            print(f"[Companion] {e}")

    def _on_companion_asked(self, text: str) -> None:
        """A question typed under the screen-share companion: it goes to the
        assistant like the main command bar, which is watching the same screen."""
        self._log.append_log(f"You: {text}")
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(text,), daemon=True).start()

    def _on_companion_x(self) -> None:
        """The user pressed the X on the companion: end the share, not just the window."""
        cb = self.on_companion_stop
        if cb is not None:
            try:
                cb()
                return
            except Exception as e:
                print(f"[Companion] stop callback failed: {e}")
        self._on_companion_toggle(False)

    def _on_companion_caption(self, status: str, caption: str) -> None:
        if self._companion is None:
            return
        if status:
            self._companion.set_status(status)
        if caption:
            self._companion.set_caption(caption)

    def _show_camera_frame(self, img_bytes: bytes):
        """Slot — display camera preview overlay (main thread)."""
        self._cam_preview.show_frame(img_bytes)
        self._cam_preview.raise_()
        cw = self.centralWidget()
        pw = _CameraPreview._W
        ph = self._cam_preview.height()
        self._cam_preview.setGeometry(
            cw.width() - self._right_panel.width() - pw - 22,
            cw.height() - ph - 28,
            pw, ph,
        )

    # --- Live camera stream in HUD area ------------------------------------
    def _on_cam_stream(self, start: bool) -> None:
        if start:
            self._hud_cam_stack.setCurrentIndex(1)
        else:
            self._hud_cam_stack.setCurrentIndex(0)
            self._cam_live_lbl.clear()

    def _on_cam_frame(self, data: bytes) -> None:
        px = QPixmap()
        px.loadFromData(data)
        if not px.isNull():
            w, h = self._cam_live_lbl.width(), self._cam_live_lbl.height()
            if w > 1 and h > 1:
                self._cam_live_lbl.setPixmap(
                    px.scaled(w, h,
                              Qt.AspectRatioMode.KeepAspectRatio,
                              Qt.TransformationMode.SmoothTransformation)
                )

    def start_camera_stream(self) -> None:
        self._cam_stop.clear()
        self._cam_stream_sig.emit(True)
        t = threading.Thread(target=self._cam_loop, daemon=True, name="cam-stream")
        t.start()

    def _cam_loop(self) -> None:
        try:
            import cv2
            # Reuse camera index detected by screen_processor (cached in api_keys.json)
            cam_idx = 0
            try:
                import json as _j
                cfg = _j.loads((CONFIG_DIR / "api_keys.json").read_text())
                cam_idx = int(cfg.get("camera_index", 0))
            except Exception:
                pass
            try:
                backend = cv2.CAP_DSHOW if _OS == "Windows" else cv2.CAP_ANY
            except AttributeError:
                backend = 0
            cap = cv2.VideoCapture(cam_idx, backend)
            if not cap.isOpened():
                cap = cv2.VideoCapture(0)
            if not cap.isOpened():
                return
            # warm-up frames
            for _ in range(5):
                cap.read()
            while not self._cam_stop.wait(0.033) and cap.isOpened():
                ret, frame = cap.read()
                if ret and frame is not None:
                    _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 65])
                    self._cam_frame_sig.emit(buf.tobytes())
            cap.release()
        except Exception as e:
            print(f"[Camera] Stream error: {e}")
        finally:
            self._cam_stream_sig.emit(False)

    def stop_camera_stream(self) -> None:
        self._cam_stop.set()

    # --- Video in the HUD area ---------------------------------------------
    #
    # Everything below runs on the Qt thread. Plugins and the assistant reach it
    # through the signals above, the same way every other panel is driven, so a
    # background thread never touches a widget.
    def _on_video_open(self, source: str, title: str, muted: bool,
                       audio_source: str = "") -> None:
        if not HAVE_VIDEO or not self._video_player:
            self._log.append_log("SYS: Video playback is not available in this Qt "
                           "install.")
            return
        # A video and the live camera cannot share the centre of the HUD.
        self._cam_stop.set()

        # A video's title is in its own language; left as written (see _show_content).
        self._video_title.setText(f"▶  {(title[:44] if title else 'VIDEO')}")
        self._video_split = bool(audio_source)
        self._video_kind = "video"
        self._video_pos_ms = self._video_dur_ms = 0
        self._video_paused = False
        # A picture may be on the surface; the two share it and only one can
        # be visible.
        self._image_item.setVisible(False)
        self._image_item.setPixmap(QPixmap())
        if self._video_item is not None:
            self._video_item.setVisible(True)
        self._video_mute_btn.setVisible(True)
        self._set_video_muted(bool(muted))

        url = (QUrl.fromLocalFile(source) if Path(source).exists()
               else QUrl(source))
        self._video_player.setSource(url)
        if self._video_split:
            self._video_sound.setSource(QUrl(audio_source))
        self._hud_cam_stack.setCurrentIndex(2)
        self._video_on = True
        # Re-run now that the video counts as playing: _set_video_muted ran
        # before this line and saw no video, so its mic check was a no-op.
        self._sync_mic_for_video()
        self._video_player.play()
        if self._video_split:
            self._video_sound.play()
            self._video_sync.start()

    def _on_image_open(self, path: str, title: str) -> None:
        """Put a still picture where the avatar sits.

        It shares the video's surface rather than adding a fourth page to the
        stack, for the reason the video shared the camera's: something takes
        the centre of the HUD for a while and then gives it back, and one
        mechanism for that cannot contradict itself. The close button, the
        stop command and the camera interlock all work on a picture already,
        because they were never about video.
        """
        pixmap = QPixmap(path)
        if pixmap.isNull():
            self._log.append_log(
                f"SYS: '{Path(path).name}' could not be shown — this Qt build "
                f"does not read that image format."
            )
            return

        self._cam_stop.set()            # the camera cannot share the centre
        if self._video_sync:
            self._video_sync.stop()
        for p in (self._video_player, self._video_sound):
            if p:
                p.stop()
                p.setSource(QUrl())
        self._video_split = False
        self._video_kind = "image"
        # Silence first: a video whose sound was on has the microphone closed,
        # and the picture replacing it must hand the microphone back.
        self._set_video_muted(True)
        self._video_mute_btn.setVisible(False)

        if self._video_item is not None:
            self._video_item.setVisible(False)
        self._image_item.setPixmap(pixmap)
        self._image_item.setVisible(True)
        self._video_title.setText(f"◧  {(title[:44] if title else 'PICTURE')}")
        self._hud_cam_stack.setCurrentIndex(2)
        self._video_on = True
        self._sync_mic_for_video()
        self._fit_video()

    def _fit_video(self, *_a) -> None:
        """Size whatever is on the surface to the panel, keeping its shape."""
        if not self._video_widget:
            return
        try:
            showing_image = self._image_item.isVisible()
            item = self._image_item if showing_image else self._video_item
            if item is None:
                return
            native = (QSizeF(self._image_item.pixmap().size()) if showing_image
                      else self._video_item.nativeSize())
            if native.isEmpty():
                return
            view = self._video_widget.viewport().size()
            scale = min(view.width() / native.width(),
                        view.height() / native.height())
            if showing_image:
                # A pixmap item has no setSize, so it is scaled instead — and
                # capped, because a thumbnail blown up to fill the panel looks
                # broken rather than large.
                item.setScale(min(scale, 2.0))
            else:
                item.setSize(QSizeF(native.width() * scale,
                                    native.height() * scale))
            self._video_scene.setSceneRect(item.sceneBoundingRect())
            self._video_widget.centerOn(item)
        except Exception:
            pass

    def _on_video_close(self) -> None:
        if self._video_sync:
            self._video_sync.stop()
        for p in (self._video_player, self._video_sound):
            if p:
                p.stop()
                p.setSource(QUrl())
        self._video_split = False
        self._video_on = False
        self._video_kind = ""
        self._image_item.setVisible(False)
        self._image_item.setPixmap(QPixmap())   # a full-resolution photo is MB
        if self._video_item is not None:
            self._video_item.setVisible(True)
        self._video_mute_btn.setVisible(True)
        self._hud_cam_stack.setCurrentIndex(0)
        self._sync_mic_for_video()      # gives the microphone back

    def _set_video_muted(self, muted: bool) -> None:
        """Silence whichever output is carrying the sound for this video."""
        muted = bool(muted)
        if self._video_audio:
            # When the sound is a separate stream this player has none, but
            # muting it too costs nothing and keeps the two paths identical.
            self._video_audio.setMuted(muted)
        if self._video_sound_out:
            self._video_sound_out.setMuted(muted)
        self._sync_video_mute_btn()
        self._sync_mic_for_video()

    def _on_video_mute(self, muted: bool) -> None:
        self._set_video_muted(muted)

    def _sync_mic_for_video(self) -> None:
        """Close the microphone while the video is making sound.

        JARVIS subtracts its OWN output from the microphone — that is what
        core/echo.py does — but a video plays through a different output
        entirely, so the guard has never heard of it and the assistant answers
        the film. There is no arrangement in which an open microphone and a
        loudspeaker in the same room do not do that.

        So the microphone closes for exactly as long as the sound is on, and
        opens again by itself the moment it goes off or the video is closed.
        Only if JARVIS closed it: a microphone the user muted themselves stays
        muted, and pressing the mute key during a video hands the decision back
        to them for good.
        """
        sound_on = bool(self._video_on and self._video_sound_out
                        and not self._video_sound_out.isMuted())
        if sound_on and not self._muted:
            self._video_auto_muted = True
            self._set_muted(True, "The video's sound is on — silence it, close "
                                  "it, or press F4 to talk. Typing still works.")
        elif not sound_on and self._video_auto_muted:
            self._video_auto_muted = False
            self._set_muted(False, "The video is quiet again.")

    def _sync_video_sound(self) -> None:
        """Keep the separate soundtrack in step with the picture.

        Two players started at the same moment do not stay together: they buffer
        independently, and measured on a real stream they were about half a
        second apart after nine seconds. So the sound is nudged back to the
        picture whenever it drifts far enough to hear — and only then, because
        correcting a smaller gap is itself audible.
        """
        if not (self._video_split and self._video_sound and self._video_player):
            return
        try:
            if self._video_player.playbackState() != QMediaPlayer.PlaybackState.PlayingState:
                return
            drift = self._video_sound.position() - self._video_player.position()
            if abs(drift) > 300:
                self._video_sound.setPosition(self._video_player.position())
        except Exception:
            pass

    def _sync_video_mute_btn(self) -> None:
        out = self._video_sound_out if self._video_split else self._video_audio
        muted = bool(out and out.isMuted())
        self._video_mute_btn.setText("🔇  SOUND OFF" if muted else "🔊  SOUND ON")

    def _toggle_video_mute(self) -> None:
        out = self._video_sound_out if self._video_split else self._video_audio
        if out:
            self._set_video_muted(not out.isMuted())

    def _on_video_error(self, *_a) -> None:
        err = ""
        try:
            err = self._video_player.errorString()
        except Exception:
            pass
        self._log.append_log(f"SYS: The video could not be played{(' — ' + err) if err else ''}.")
        self._on_video_close()

    def stop_video(self) -> None:
        self._video_close_sig.emit()

    def video_is_playing(self) -> bool:
        return bool(self._video_on)

    # ── position and pause, asked for by voice ───────────────────────────────
    # "Skip ahead 30 seconds", "go to 1:20", "pause it": the player knows exactly
    # where it is, so these are exact — unlike a seek sent as arrow keys to some
    # other application.

    def _on_video_position(self, ms: int) -> None:
        self._video_pos_ms = int(ms)

    def _on_video_duration(self, ms: int) -> None:
        self._video_dur_ms = int(ms)

    def _on_video_playback(self, state) -> None:
        self._video_paused = state == QMediaPlayer.PlaybackState.PausedState

    def _on_video_seek(self, seconds: float, relative: bool) -> None:
        p = self._video_player
        if not (HAVE_VIDEO and p and self._video_on and getattr(self, "_video_kind", "") == "video"):
            return
        target = p.position() + seconds * 1000 if relative else seconds * 1000
        duration = p.duration()
        if duration > 0:
            target = min(target, max(0, duration - 500))
        target = int(max(0, target))
        p.setPosition(target)
        if self._video_split and self._video_sound:
            self._video_sound.setPosition(target)
        self._video_pos_ms = target

    def _on_video_pause(self, paused: bool) -> None:
        if not (HAVE_VIDEO and self._video_player and self._video_on
                and getattr(self, "_video_kind", "") == "video"):
            return
        players = [self._video_player] + ([self._video_sound] if self._video_split and self._video_sound else [])
        for player in players:
            player.pause() if paused else player.play()
        if self._video_split and self._video_sync:
            if paused:
                self._video_sync.stop()
            else:
                self._video_sync.start()

    def video_state(self) -> dict:
        """What is on the display: kind ('video' | 'image' | ''), position and
        duration in seconds, paused. Safe to read from any thread."""
        kind = getattr(self, "_video_kind", "") if self._video_on else ""
        return {"kind": kind,
                "position": getattr(self, "_video_pos_ms", 0) / 1000.0,
                "duration": getattr(self, "_video_dur_ms", 0) / 1000.0,
                "paused": bool(getattr(self, "_video_paused", False))}

    # ------------------------------------------------------------------
    # Icon generation — arc-reactor style, rendered with Pillow
    # ------------------------------------------------------------------
    @staticmethod
    def _build_jarvis_icon(out_path: Path) -> bool:
        """
        Render a JARVIS arc-reactor icon at 4× resolution and downsample
        for crisp results at all sizes. Saves a multi-res .ico to out_path.
        Returns True on success.
        """
        try:
            import math
            import PIL.Image
            import PIL.ImageDraw
            import PIL.ImageFilter
        except ImportError:
            return False

        CYAN   = (0, 212, 255)
        DIM    = (0, 100, 140)
        DARK   = (0, 6, 10)
        GLOW   = (0, 160, 200)
        WHITE  = (220, 240, 255)

        def _render(sz: int) -> PIL.Image.Image:
            S  = sz * 4                     # draw at 4× then downscale
            img = PIL.Image.new("RGBA", (S, S), (0, 0, 0, 0))
            d   = PIL.ImageDraw.Draw(img)
            cx = cy = S // 2

            # ── filled background circle ──────────────────────────────────
            R = S // 2 - 2
            d.ellipse([cx-R, cy-R, cx+R, cy+R], fill=(*DARK, 255))

            # ── outer border ring ─────────────────────────────────────────
            lw = max(2, S // 40)
            d.ellipse([cx-R, cy-R, cx+R, cy+R],
                      outline=(*CYAN, 220), width=lw)

            # ── mid decorative ring ───────────────────────────────────────
            R2 = int(R * 0.72)
            d.ellipse([cx-R2, cy-R2, cx+R2, cy+R2],
                      outline=(*DIM, 180), width=max(1, lw // 2))

            # ── 6 radial spokes (hex bolt) ────────────────────────────────
            R_inner = int(R * 0.30)
            R_outer = int(R * 0.62)
            spoke_w = max(1, S // 80)
            for i in range(6):
                angle = math.radians(i * 60 - 30)
                x1 = cx + int(R_inner * math.cos(angle))
                y1 = cy + int(R_inner * math.sin(angle))
                x2 = cx + int(R_outer * math.cos(angle))
                y2 = cy + int(R_outer * math.sin(angle))
                d.line([x1, y1, x2, y2], fill=(*GLOW, 200), width=spoke_w)

            # ── 6 tick marks on outer ring ────────────────────────────────
            for i in range(6):
                angle = math.radians(i * 60)
                for dr in range(lw * 2):
                    rx = (R - lw - dr)
                    d.point(
                        [cx + int(rx * math.cos(angle)),
                         cy + int(rx * math.sin(angle))],
                        fill=(*WHITE, 220),
                    )

            # ── inner glowing ring ────────────────────────────────────────
            Ri = int(R * 0.26)
            d.ellipse([cx-Ri, cy-Ri, cx+Ri, cy+Ri],
                      outline=(*CYAN, 255), width=max(2, lw))

            # ── bright glow soft blur applied before core ─────────────────
            # (draw a slightly larger cyan circle on a separate layer)
            glow_layer = PIL.Image.new("RGBA", (S, S), (0, 0, 0, 0))
            gd = PIL.ImageDraw.Draw(glow_layer)
            Rc = int(R * 0.13)
            gd.ellipse([cx-Rc*2, cy-Rc*2, cx+Rc*2, cy+Rc*2],
                       fill=(*CYAN, 110))
            glow_layer = glow_layer.filter(PIL.ImageFilter.GaussianBlur(S // 14))
            img = PIL.Image.alpha_composite(img, glow_layer)
            d   = PIL.ImageDraw.Draw(img)

            # ── core dot ──────────────────────────────────────────────────
            d.ellipse([cx-Rc, cy-Rc, cx+Rc, cy+Rc], fill=(*WHITE, 255))

            # ── downscale to target size ──────────────────────────────────
            return img.resize((sz, sz), PIL.Image.LANCZOS)

        try:
            sizes  = [256, 128, 64, 48, 32, 16]
            frames = [_render(s) for s in sizes]
            frames[0].save(
                out_path,
                format="ICO",
                append_images=frames[1:],
                sizes=[(s, s) for s in sizes],
            )
            return True
        except Exception as e:
            print(f"[Shortcut] ⚠️  Icon generation failed: {e}")
            return False

    @staticmethod
    def _create_lnk_windows(lnk: str, target: str, args: str,
                             work_dir: str, icon_loc: str) -> None:
        """
        Create a Windows .lnk shortcut WITHOUT launching PowerShell or cmd.
        Tries win32com (pywin32) first; falls back to wscript.exe + VBScript.
        wscript.exe is a GUI-mode host — it never opens a console window.
        """
        # ── Option 1: pywin32 (pure Python COM, zero subprocess) ──────────
        try:
            from win32com.client import Dispatch   # type: ignore
            sh = Dispatch("WScript.Shell")
            sc = sh.CreateShortCut(lnk)
            sc.TargetPath       = target
            sc.Arguments        = f'"{args}"'
            sc.WorkingDirectory = work_dir
            sc.Description      = "J.A.R.V.I.S AI Assistant"
            sc.IconLocation     = icon_loc
            sc.save()
            return
        except ImportError:
            pass

        # ── Option 2: wscript.exe + VBScript (always available on Windows,
        #    GUI-mode executable — never opens a console window) ────────────
        vbs = "\n".join([
            'Set ws = CreateObject("WScript.Shell")',
            f'Set sc = ws.CreateShortcut("{lnk}")',
            f'sc.TargetPath = "{target}"',
            f'sc.Arguments = Chr(34) & "{args}" & Chr(34)',
            f'sc.WorkingDirectory = "{work_dir}"',
            'sc.Description = "J.A.R.V.I.S AI Assistant"',
            f'sc.IconLocation = "{icon_loc}"',
            'sc.Save',
        ])
        import tempfile
        fd, tmp = tempfile.mkstemp(suffix=".vbs")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(vbs)
            proc = subprocess.Popen(
                ["wscript.exe", "/nologo", tmp],
                creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW,
            )
            proc.wait(timeout=10)
        finally:
            try:
                os.unlink(tmp)
            except Exception:
                pass

    @staticmethod
    def _get_desktop_dir() -> Path:
        """
        Resolve the user's REAL desktop directory instead of assuming
        ~/Desktop, which breaks when:
          • OneDrive "Known Folder Move" relocates the desktop
            (C:/Users/x/OneDrive/Desktop) — very common on Win 10/11;
          • the XDG desktop is localized on Linux (~/Masaüstü,
            ~/Schreibtisch, ~/Bureau, …).
        Falls back to ~/Desktop only as a last resort.
        """
        home = Path.home()
        _os = platform.system()

        if _os == "Windows":
            # ── 1) SHGetKnownFolderPath(FOLDERID_Desktop) — the canonical
            #       answer; follows OneDrive redirection. No dependencies. ──
            try:
                import ctypes
                from ctypes import wintypes

                class _GUID(ctypes.Structure):
                    _fields_ = [("Data1", wintypes.DWORD),
                                ("Data2", wintypes.WORD),
                                ("Data3", wintypes.WORD),
                                ("Data4", ctypes.c_ubyte * 8)]

                # FOLDERID_Desktop {B4BFCC3A-DB2C-424C-B029-7FE99A87C641}
                fid = _GUID(0xB4BFCC3A, 0xDB2C, 0x424C,
                            (ctypes.c_ubyte * 8)(0xB0, 0x29, 0x7F, 0xE9,
                                                 0x9A, 0x87, 0xC6, 0x41))
                buf = ctypes.c_wchar_p()
                if ctypes.windll.shell32.SHGetKnownFolderPath(
                        ctypes.byref(fid), 0, None, ctypes.byref(buf)) == 0:
                    p = Path(buf.value)
                    ctypes.windll.ole32.CoTaskMemFree(buf)
                    if p.is_dir():
                        return p
            except Exception:
                pass

            # ── 2) Registry: User Shell Folders (may contain %VARS%) ──────
            try:
                import winreg
                with winreg.OpenKey(
                        winreg.HKEY_CURRENT_USER,
                        r"Software\Microsoft\Windows\CurrentVersion"
                        r"\Explorer\User Shell Folders") as key:
                    val, _t = winreg.QueryValueEx(key, "Desktop")
                p = Path(os.path.expandvars(val))
                if p.is_dir():
                    return p
            except Exception:
                pass

        elif _os == "Linux":
            # ── xdg-user-dir honours localized names (~/Masaüstü, …) ──────
            try:
                out = subprocess.run(["xdg-user-dir", "DESKTOP"],
                                     capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5)
                p = Path(out.stdout.strip())
                if out.stdout.strip() and p != home and p.is_dir():
                    return p
            except Exception:
                pass
            try:
                cfg = home / ".config" / "user-dirs.dirs"
                for line in cfg.read_text(encoding="utf-8").splitlines():
                    line = line.strip()
                    if line.startswith("XDG_DESKTOP_DIR"):
                        val = line.split("=", 1)[1].strip().strip('"')
                        p = Path(val.replace("$HOME", str(home)))
                        if p != home and p.is_dir():
                            return p
            except Exception:
                pass

        # macOS: ~/Desktop is always the real path (localization is
        # display-only). Everything else lands here as a last resort.
        return home / "Desktop"

    def _create_desktop_shortcut(self):
        """
        Create a desktop shortcut on Windows / macOS / Linux.
        Never opens a terminal, console, or PowerShell window on any platform.
        """
        import stat as _stat
        script  = Path(__file__).resolve().parent.parent / "main.py"
        python  = Path(sys.executable)
        desktop = self._get_desktop_dir()

        # Arc-reactor icon (.ico — also exported as .png for Linux/macOS)
        ico_path = Path(__file__).resolve().parent.parent / "config" / "jarvis.ico"
        if not ico_path.exists():
            self._build_jarvis_icon(ico_path)

        try:
            _os = platform.system()

            # ── Windows ───────────────────────────────────────────────────────
            if _os == "Windows":
                pythonw  = python.parent / "pythonw.exe"
                target   = str(pythonw if pythonw.exists() else python)
                lnk      = str(desktop / "J.A.R.V.I.S.lnk")
                icon_loc = str(ico_path) if ico_path.exists() else f"{target},0"
                self._create_lnk_windows(lnk, target, str(script),
                                         str(script.parent), icon_loc)

            # ── macOS — proper .app bundle (no Terminal window) ───────────────
            elif _os == "Darwin":
                app     = desktop / "J.A.R.V.I.S.app"
                mac_dir = app / "Contents" / "MacOS"
                res_dir = app / "Contents" / "Resources"
                mac_dir.mkdir(parents=True, exist_ok=True)
                res_dir.mkdir(exist_ok=True)

                # Launcher executable (bash — runs as background process,
                # macOS does NOT open Terminal for executables inside .app bundles)
                launcher = mac_dir / "JARVIS"
                launcher.write_text(
                    "#!/usr/bin/env bash\n"
                    f'cd "{script.parent}"\n'
                    f'exec "{python}" "{script}"\n'
                )
                launcher.chmod(launcher.stat().st_mode
                               | _stat.S_IEXEC | _stat.S_IXGRP | _stat.S_IXOTH)

                # Minimal Info.plist (required for .app recognition)
                (app / "Contents" / "Info.plist").write_text(
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                    '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                    '<plist version="1.0"><dict>\n'
                    '  <key>CFBundleExecutable</key><string>JARVIS</string>\n'
                    '  <key>CFBundleIdentifier</key>'
                    '<string>com.jarvis.assistant</string>\n'
                    '  <key>CFBundleName</key><string>J.A.R.V.I.S</string>\n'
                    '  <key>CFBundlePackageType</key><string>APPL</string>\n'
                    '  <key>CFBundleVersion</key><string>1.0</string>\n'
                    '</dict></plist>\n'
                )

                # Optional: copy icon as .icns (skip silently if Pillow is missing)
                try:
                    import PIL.Image
                    icns = res_dir / "AppIcon.icns"
                    PIL.Image.open(ico_path).save(icns, format="ICNS")
                    # Inject icon reference into plist
                    plist = app / "Contents" / "Info.plist"
                    txt = plist.read_text()
                    plist.write_text(
                        txt.replace(
                            '</dict></plist>',
                            '  <key>CFBundleIconFile</key>'
                            '<string>AppIcon</string>\n</dict></plist>\n',
                        )
                    )
                except Exception:
                    pass  # icon is optional

            # ── Linux — .desktop file (Terminal=false, no console) ────────────
            else:
                # Export .ico → .png for better desktop integration
                png_path = ico_path.with_suffix(".png")
                if not png_path.exists() and ico_path.exists():
                    try:
                        import PIL.Image
                        PIL.Image.open(ico_path).resize(
                            (256, 256), PIL.Image.LANCZOS
                        ).save(png_path, format="PNG")
                    except Exception:
                        png_path = ico_path  # fallback to .ico

                icon_line = f"Icon={png_path}\n" if png_path.exists() else ""
                desk = desktop / "J.A.R.V.I.S.desktop"
                desk.write_text(
                    "[Desktop Entry]\n"
                    "Name=J.A.R.V.I.S\n"
                    f"Exec={python} {script}\n"
                    f"Path={script.parent}\n"
                    "Type=Application\n"
                    "Terminal=false\n"
                    "Categories=Utility;\n"
                    + icon_line
                )
                desk.chmod(desk.stat().st_mode | 0o755)

            self._log.append_log("SYS: Desktop shortcut created.")
        except Exception as e:
            self._log.append_log(f"ERR: Shortcut failed — {e}")

    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_side_columns()
        cw = self.centralWidget()
        if getattr(self, "_rundown", None) is not None:
            self._rundown.setGeometry(self._rundown.parentWidget().rect())
        for ov in self._popups():
            if ov.isVisible():
                self._fit_popup(ov)
        # Camera preview — bottom-right corner of the center/HUD area
        pw = _CameraPreview._W
        ph = self._cam_preview.height() or _CameraPreview._H
        self._cam_preview.setGeometry(
            cw.width() - self._right_panel.width() - pw - 22,
            cw.height() - ph - 28,
            pw, ph,
        )
        # Clipboard panel — bottom-center
        if hasattr(self, '_clipboard_panel') and self._clipboard_panel.isVisible():
            self._position_clipboard_panel()
        # Quick drawer — reposition if open
        if hasattr(self, '_quick_drawer') and self._quick_drawer.isVisible():
            self._position_quick_drawer()
        if hasattr(self, '_ctrl_drawer') and self._ctrl_drawer.isVisible():
            self._position_ctrl_drawer()
        self._fit_video()
        QTimer.singleShot(0, self._update_connectors)

    def _update_metrics(self):
        snap = _metrics.snapshot()

        cpu, mem = snap["cpu"], snap["mem"]
        self._g_cpu.set_value(cpu, f"{cpu:.0f}%")
        self._g_mem.set_value(mem, f"{mem:.0f}%")

        gpu = snap["gpu"]
        if gpu >= 0:
            self._g_gpu.set_value(gpu, f"{gpu:.0f}%")
        else:
            self._g_gpu.set_value(0, "N/A")

        tmp = snap["tmp"]
        self._row_temp.set_value(f"{tmp:.0f} °C" if tmp >= 0 else "N/A")

        # The disk the system runs from: amber from 85 %, where a full disk
        # starts to slow the computer down.
        if hasattr(self, "_g_disk"):
            try:
                root = os.environ.get("SystemDrive", "C:") + "\\" if _OS == "Windows" else "/"
                du = psutil.disk_usage(root)
                self._g_disk.set_value(du.percent, f"{du.percent:.0f}%")
            except Exception:
                self._g_disk.set_value(0, "N/A")

        # NET in MB/s: the graph scales itself, the panel header carries the figure
        net = snap["net"]
        self._net_spark.push(net)
        rate = f"{net * 1024:.0f} KB/s" if net < 1.0 else f"{net:.1f} MB/s"
        self._net_panel.set_code(rate)
        self._row_net.set_value(rate)
        # The centre core carries the same readings on its own arcs.
        try:
            self.hud.set_readouts(cpu, mem, rate)
        except Exception:
            pass

        try:
            elapsed = time.time() - psutil.boot_time()
            h = int(elapsed // 3600)
            m = int((elapsed % 3600) // 60)
            self._row_uptime.set_value(f"{h:02d}:{m:02d}", "GREEN")
        except Exception:
            self._row_uptime.set_value("--:--", "GREEN")

        try:
            self._row_proc.set_value(str(len(psutil.pids())))
        except Exception:
            self._row_proc.set_value("--")
        self._update_connectors()

    def _build_header(self) -> QWidget:
        w = HeaderBar()
        w.setFixedHeight(58)
        self._header = w
        lay = QHBoxLayout(w)
        lay.setContentsMargins(14, 6, 14, 8)
        lay.setSpacing(10)
        lay.addWidget(ArcLogo())

        name_col = QVBoxLayout()
        name_col.setSpacing(0)
        display = self._assistant_name.upper()
        self._title_lbl = QLabel(display)
        self._title_lbl.setFont(px_font(19, QFont.Weight.Light, spacing=3.5))
        self._title_lbl.setStyleSheet(f"color: {C.WHITE}; background: transparent;")
        self._title_lbl.setToolTip(self._subtitle(display))
        name_col.addWidget(self._title_lbl)
        self._sub_lbl = QLabel(f"{APP_VERSION}  ·  PERSONAL AI SYSTEM")
        self._sub_lbl.setFont(px_font(9, QFont.Weight.DemiBold, spacing=2.2))
        self._sub_lbl.setStyleSheet(f"color: {C.PRI_DIM}; background: transparent;")
        name_col.addWidget(self._sub_lbl)
        lay.addLayout(name_col)
        lay.addStretch()

        self._state_chip = StateChip()
        self._state_chip.setFixedSize(220, 34)
        lay.addWidget(self._state_chip)
        lay.addStretch()

        clock_col = QVBoxLayout()
        clock_col.setSpacing(0)
        self._clock_lbl = QLabel("00:00:00")
        self._clock_lbl.setFont(px_font(22, QFont.Weight.Light, mono=True, spacing=1))
        self._clock_lbl.setStyleSheet(f"color: {C.WHITE}; background: transparent;")
        self._clock_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        clock_col.addWidget(self._clock_lbl)
        self._date_lbl = QLabel("")
        self._date_lbl.setFont(px_font(9, QFont.Weight.DemiBold, spacing=1.6))
        self._date_lbl.setStyleSheet(f"color: {C.PRI_DIM}; background: transparent;")
        self._date_lbl.setAlignment(Qt.AlignmentFlag.AlignRight)
        clock_col.addWidget(self._date_lbl)
        lay.addLayout(clock_col)
        return w

    def _tick_clock(self):
        self._clock_lbl.setText(time.strftime("%H:%M:%S"))
        self._date_lbl.setText(time.strftime("%a %d %b %Y"))

    @staticmethod
    def _subtitle(display: str) -> str:
        return ("Just A Rather Very Intelligent System"
                if display.replace(".", "") == "JARVIS" else "Personal AI Assistant")

    def _fit_side_columns(self) -> None:
        """Side columns grow with the window, within limits, so the centre keeps
        the space a larger window was opened for."""
        W = self.width()
        if hasattr(self, "_left_panel"):
            self._left_panel.setFixedWidth(max(190, min(250, int(W * 0.19))))
        if hasattr(self, "_right_panel"):
            self._right_panel.setFixedWidth(max(290, min(400, int(W * 0.27))))
        self._fit_studio()
        # The network graph is the first thing to give up its space: below this
        # height the gauges and the task list need it more, and the rate itself
        # is still in STATUS.
        if hasattr(self, "_net_panel"):
            self._net_panel.setVisible(self.height() >= 820 and LOOK.module_on("network"))
        if hasattr(self, "_status_panel"):
            self._status_panel.setVisible(self.height() >= 900 and LOOK.module_on("status"))
        if hasattr(self, "_sys_panel"):
            self._sys_panel.setVisible(LOOK.module_on("systems"))
        if hasattr(self, "_apps_panel"):
            self._apps_panel.setVisible(_OS == "Windows" and LOOK.module_on("windows"))
        if hasattr(self, "_tasks_panel"):
            self._tasks_panel.setVisible(LOOK.module_on("tasks"))
        if hasattr(self, "_left_panel"):
            self._left_panel.setVisible(any(
                LOOK.module_on(k) for k in ("systems", "windows", "network", "status", "tasks")))
        QTimer.singleShot(0, self._update_connectors)

    def _refresh_identity_rows(self) -> None:
        """Engine and voice, read from config — on start and whenever they change."""
        try:
            from memory.config_manager import get_provider_mode, get_voice
            mode = str(get_provider_mode() or "gemini")
            engine = "GEMINI LIVE" if mode == "gemini" else f"LOCAL {mode.upper()}"
            voice = str(get_voice() or "--").upper()
        except Exception:
            engine, voice = "GEMINI LIVE", "--"
        self._engine_label = engine
        if hasattr(self, "_row_engine"):
            self._row_engine.set_value(engine, "PRI")
            self._row_voice.set_value(voice)
        self._refresh_status_strip()

    def _refresh_status_strip(self) -> None:
        if not hasattr(self, "_status_strip"):
            return
        mic = ("MIC · MUTED", "MUTED_C") if self._muted else ("MIC · LIVE", "GREEN")
        self._status_strip.set_items([
            (f"ENGINE · {getattr(self, '_engine_label', 'GEMINI LIVE')}", "GREEN"),
            mic,
            (f"PROTOCOL · {APP_PROTOCOL}", "PRI"),
        ])

    def _build_left_panel(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        w.setFixedWidth(200)
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        sysp = HoloPanel("SYSTEMS", "LIVE")
        self._sys_panel = sysp
        sysp.set_side("left", 1)
        grid_w = QWidget()
        grid_w.setStyleSheet("background: transparent;")
        grid = QGridLayout(grid_w)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(2)
        self._g_cpu = RingGauge("CPU")
        self._g_mem = RingGauge("MEMORY")
        self._g_gpu = RingGauge("GPU")
        self._g_disk = RingGauge("DISK")
        for i, g in enumerate((self._g_cpu, self._g_mem, self._g_gpu, self._g_disk)):
            grid.addWidget(g, i // 2, i % 2)
        sysp.body.addWidget(grid_w)
        lay.addWidget(sysp)

        # The open apps, as tiles: a click brings that app to the front
        # (actions/window_control - never the assistant's own windows).
        self._apps_panel = HoloPanel("WINDOWS", "")
        self._apps_panel.set_side("left", 2)
        self._app_tiles = AppTiles()
        self._app_tiles.picked.connect(self._focus_app)
        self._apps_panel.body.addWidget(self._app_tiles)
        self._apps_panel.setVisible(_OS == "Windows")
        lay.addWidget(self._apps_panel)

        self._net_panel = HoloPanel("NETWORK", "--")
        self._net_panel.set_side("left", 3)
        self._net_spark = Sparkline(samples=60, floor=0.25)
        self._net_panel.body.addWidget(self._net_spark)
        lay.addWidget(self._net_panel)

        stp = HoloPanel("STATUS", "")
        self._status_panel = stp
        stp.set_side("left", 4)
        os_name = {"Windows": "WINDOWS", "Darwin": "MACOS", "Linux": "LINUX"}.get(_OS, _OS.upper())
        self._row_uptime = DataRow("UPTIME", "--:--", "GREEN")
        self._row_temp = DataRow("CPU TEMP", "--")
        self._row_proc = DataRow("PROCESSES", "--")
        self._row_net = DataRow("NETWORK", "--")
        self._row_os = DataRow("PLATFORM", os_name)
        self._row_engine = DataRow("ENGINE", "--", "PRI")
        self._row_voice = DataRow("VOICE", "--")
        for row in (self._row_uptime, self._row_temp, self._row_proc, self._row_net, self._row_os,
                    self._row_engine, self._row_voice):
            stp.body.addWidget(row)
        lay.addWidget(stp)

        # Background tasks (core/tasks). Read from the engine every two seconds —
        # an in-memory list, no disk — and hidden rows cost nothing to paint.
        self._tasks_panel = HoloPanel("TASKS", "")
        self._tasks_panel.set_side("left", 5)
        rows_box = QWidget()
        rows_box.setStyleSheet("background: transparent;")
        rows_lay = QVBoxLayout(rows_box)
        rows_lay.setContentsMargins(0, 0, 4, 0)
        rows_lay.setSpacing(6)
        self._task_rows = []
        for _ in range(6):
            row = TaskRow()
            row.clicked.connect(self._open_task)
            row.cancelled.connect(self._cancel_task)
            row.hide()
            rows_lay.addWidget(row)
            self._task_rows.append(row)
        self._tasks_empty = QLabel("No background tasks yet.")
        self._tasks_empty.setFont(px_font(10))
        self._tasks_empty.setWordWrap(True)
        self._tasks_empty.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        rows_lay.addWidget(self._tasks_empty)
        rows_lay.addStretch()
        # Scrolls rather than grows: the column must fit an 580-pixel-high
        # window, and a task list that pushes the gauges into each other is
        # worse than one that scrolls.
        scroll = QScrollArea()
        scroll.setWidget(rows_box)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())
        scroll.viewport().setStyleSheet("background: transparent;")
        scroll.setMinimumHeight(24)

        # Routines (core/routines) share the panel, switched from its header: the
        # column has no room for another panel, and both lists answer the same
        # question — what is the assistant doing without being asked.
        from PyQt6.QtWidgets import QStackedWidget
        r_box = QWidget()
        r_box.setStyleSheet("background: transparent;")
        r_lay = QVBoxLayout(r_box)
        r_lay.setContentsMargins(0, 0, 4, 0)
        r_lay.setSpacing(6)
        self._routine_rows = []
        for _ in range(12):
            row = RoutineRow()
            row.clicked.connect(self._open_routine)
            row.toggled.connect(self._toggle_routine)
            row.hide()
            r_lay.addWidget(row)
            self._routine_rows.append(row)
        self._routines_empty = QLabel("No routines yet. Ask for one by voice — "
                                      "\"every weekday at 08:30, tell me the weather\".")
        self._routines_empty.setFont(px_font(10))
        self._routines_empty.setWordWrap(True)
        self._routines_empty.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        r_lay.addWidget(self._routines_empty)
        r_lay.addStretch()
        r_scroll = QScrollArea()
        r_scroll.setWidget(r_box)
        r_scroll.setWidgetResizable(True)
        r_scroll.setFrameShape(QFrame.Shape.NoFrame)
        r_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        r_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }" + scroll_css())
        r_scroll.viewport().setStyleSheet("background: transparent;")
        r_scroll.setMinimumHeight(24)

        self._tasks_stack = QStackedWidget()
        self._tasks_stack.setStyleSheet("background: transparent;")
        self._tasks_stack.addWidget(scroll)
        self._tasks_stack.addWidget(r_scroll)
        self._tasks_panel.body.addWidget(self._tasks_stack)

        self._panel_switch = QPushButton("ROUTINES")
        self._panel_switch.setFixedSize(76, 20)
        self._panel_switch.setFont(px_font(9, QFont.Weight.DemiBold))
        self._panel_switch.setCursor(Qt.CursorShape.PointingHandCursor)
        self._panel_switch.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._panel_switch.setStyleSheet(btn_css("dim", align="center"))
        self._panel_switch.clicked.connect(self._flip_tasks_panel)
        self._tasks_panel.add_header_widget(self._panel_switch)
        lay.addWidget(self._tasks_panel, stretch=1)
        self._tasks_tmr = QTimer(self)
        self._tasks_tmr.timeout.connect(self._refresh_tasks)
        self._tasks_tmr.start(2000)
        self._refresh_identity_rows()
        return w

    def _flip_tasks_panel(self) -> None:
        to_routines = self._tasks_stack.currentIndex() == 0
        self._tasks_stack.setCurrentIndex(1 if to_routines else 0)
        self._tasks_panel.set_title("ROUTINES" if to_routines else "TASKS")
        self._panel_switch.setText("TASKS" if to_routines else "ROUTINES")
        self._refresh_tasks()

    def _refresh_routines(self) -> None:
        import time as _time
        try:
            from core.routines import desktop
            eng = desktop.engine()
            items = eng.list() if eng else []
        except Exception:
            eng, items = None, []

        def when(r: dict) -> str:
            try:
                text = eng.describe(r)
            except Exception:
                text = ""
            if r["trigger"]["type"] == "time" and r.get("next_ts") and r.get("enabled"):
                text = f"next {_time.strftime('%a %H:%M', _time.localtime(r['next_ts']))} · {text}"
            return text

        def order(r: dict):
            timed = r["trigger"]["type"] == "time"
            return (not r.get("enabled"), timed, float(r.get("next_ts") or 0) if timed else 0.0)

        items.sort(key=order)
        for i, row in enumerate(self._routine_rows):
            r = dict(items[i], _when=when(items[i])) if i < len(items) else None
            row.set_routine(r)
            row.setVisible(r is not None)
        self._routines_empty.setVisible(not items)
        on = sum(1 for r in items if r.get("enabled"))
        self._tasks_panel.set_code(f"{on} ON" if items else "")

    def _toggle_routine(self, rid: str, enabled: bool) -> None:
        try:
            from core.routines import desktop
            eng = desktop.engine()
            if eng is None:
                return
            r = eng.update(rid, enabled=bool(enabled))
            if r.get("builtin") == "briefing":
                # The MORNING BRIEF switch in the drawer tells the same story.
                desktop.mirror_brief_switch(r["enabled"])
                self._update_brief_btn(r["enabled"])
        except Exception as e:
            self._log.append_log(f"SYS: Routine not changed — {e}")
        self._refresh_routines()

    def _open_routine(self, rid: str) -> None:
        import time as _time
        try:
            from core.routines import desktop
            eng = desktop.engine()
            r = eng.get(rid) if eng else None
        except Exception:
            eng, r = None, None
        if not r:
            return
        stamp = lambda ts: _time.strftime("%Y-%m-%d %H:%M", _time.localtime(ts))  # noqa: E731
        lines = [r["name"], "", f"When: {eng.describe(r)}"]
        if r["trigger"]["type"] == "time" and r.get("next_ts") and r.get("enabled"):
            lines.append(f"Next: {stamp(r['next_ts'])}")
        what = {"say": "Says", "prompt": "Carries out", "task": "Background task"}.get(r["kind"])
        if what and r.get("text"):
            lines.append(f"{what}: {r['text']}")
        for key, value in (r.get("options") or {}).items():
            if isinstance(value, list):
                lines.append(f"{key}:")
                lines += [f"  · {v}" for v in value]
            elif value not in ("", None):
                lines.append(f"{key}: {value}")
        state = "on" if r.get("enabled") else "off"
        lines.append(f"State: {state}{' · held back in quiet hours' if r.get('quiet') else ''}"
                     f" · ran {int(r.get('runs') or 0)} times")
        if r.get("last_run"):
            lines.append(f"Last: {stamp(r['last_run'])} — {r.get('last_result') or ''}")
        lines += ["", "Change it by voice — \"move the briefing to 08:30\", "
                      "\"turn the check-in off\", \"remind me every Friday at 17:00\"."]
        self._show_content("ROUTINE", "\n".join(lines)[:4000])

    def _refresh_tasks(self) -> None:
        if getattr(self, "_tasks_stack", None) is not None and self._tasks_stack.currentIndex() == 1:
            self._refresh_routines()
            return
        try:
            from core.tasks import desktop
            eng = desktop.engine()
            tasks = eng.list(12) if eng else []
        except Exception:
            tasks = []
        active = [t for t in tasks if t["status"] in ("running", "waiting_quota", "queued", "scheduled")]
        shown = (active + [t for t in tasks if t not in active])[:len(self._task_rows)]
        for i, row in enumerate(self._task_rows):
            task = shown[i] if i < len(shown) else None
            row.set_task(task)
            row.setVisible(task is not None)
        self._tasks_empty.setVisible(not shown)
        self._tasks_panel.set_code(f"{len(active)} ACTIVE" if active else "")

    def _cancel_task(self, tid: str) -> None:
        try:
            from core.tasks import desktop
            eng = desktop.engine()
            if eng and eng.cancel(tid):
                self._log.append_log("SYS: Task cancelled.")
        except Exception as e:
            self._log.append_log(f"ERR: cancel — {e}")
        self._refresh_tasks()

    def _open_task(self, tid: str) -> None:
        try:
            from core.tasks import desktop
            eng = desktop.engine()
            t = eng.get(tid) if eng else None
        except Exception:
            t = None
        if not t:
            return
        if t["status"] == "done":
            body = f"{t['title']}\n\n{(t.get('result') or '').strip()}"
            if t.get("report"):
                body += f"\n\n— Full report: {t['report']}"
        else:
            head = (f"{t['title']}\n\n{t['status']} · {t['used']['seconds'] / 60:.1f}/"
                    f"{t['budget']['minutes']} min · {t['used']['rounds']} rounds")
            if t.get("error"):
                head += f"\n{t['error']}"
            lines = [f"· {e['text']}" for e in (t.get("events") or [])[-14:]
                     if e.get("kind") in ("progress", "tool", "note", "state", "finding")]
            body = head + "\n\n" + "\n".join(lines)
        self._show_content("BACKGROUND TASK", body[:4000])

    def _build_right_panel(self) -> QWidget:
        w = QWidget()
        w.setStyleSheet("background: transparent;")
        w.setFixedWidth(300)
        lay = QVBoxLayout(w)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)

        comm = HoloPanel("COMMUNICATIONS", "LOG")
        comm.set_side("right", 6)
        self._comm_panel = comm
        self._log = LogWidget()
        comm.body.addWidget(self._log)
        lay.addWidget(comm, stretch=1)

        cmd = HoloPanel("COMMAND", "INPUT")
        cmd.set_side("right", 7)
        self._cmd_panel = cmd
        self._drop_zone = FileDropZone()
        self._drop_zone.file_selected.connect(self._on_file_selected)
        cmd.body.addWidget(self._drop_zone)

        self._file_hint = QLabel("No file loaded")
        self._file_hint.setFont(px_font(10))
        self._file_hint.setStyleSheet(f"color: {C.TEXT_DIM}; background: transparent;")
        self._file_hint.setWordWrap(True)
        cmd.body.addWidget(self._file_hint)

        cmd.body.addWidget(self._build_input_row())

        row = QHBoxLayout()
        row.setSpacing(8)
        self._mute_btn = IconButton("mic", 38, "MIC ACTIVE", "GREEN")
        self._mute_btn.setToolTip("Mute or unmute the microphone  [F4]")
        self._mute_btn.clicked.connect(self._toggle_mute)
        self._style_mute_btn()
        row.addWidget(self._mute_btn, 1)
        self._interrupt_btn = IconButton("stop", 38, "INTERRUPT", "MUTED_C")
        self._interrupt_btn.setToolTip("Stop the assistant mid-sentence  [ESC]")
        self._interrupt_btn.clicked.connect(self._do_interrupt)
        row.addWidget(self._interrupt_btn, 1)
        cmd.body.addLayout(row)
        self._share_btn = IconButton("screen", 38, "SHARE SCREEN", "PRI")
        self._share_btn.setToolTip("Let JARVIS watch your screen and comment live  [F7]")
        self._share_btn.clicked.connect(self._toggle_share)
        cmd.body.addWidget(self._share_btn)
        sc_share = QShortcut(QKeySequence("F7"), self)   # F6 is the Studio
        sc_share.activated.connect(self._toggle_share)
        lay.addWidget(cmd)
        return w

    def _build_quick_drawer(self) -> QWidget:
        """Floating panel under the gear: the things you set once."""
        self._BTN_PRI, self._BTN_DIM = btn_css("primary"), btn_css("dim")
        w = HoloPanel("SETUP", "", parent=self.centralWidget())
        w.setObjectName("QuickDrawer")
        w.hide()
        lay = w.body
        lay.setSpacing(5)

        def _btn(text, slot, style=None):
            b = QPushButton(text)
            b.setFixedHeight(30)
            b.setFont(px_font(11, QFont.Weight.DemiBold, spacing=1.2))
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(style or self._BTN_DIM)
            b.clicked.connect(slot)
            lay.addWidget(b)
            return b

        _btn("◉  REMOTE CONTROL", self._open_remote, self._BTN_PRI)
        _btn("⊞  CREATE DESKTOP SHORTCUT", self._create_desktop_shortcut)
        self._autostart_btn = _btn("◉  AUTO-START: OFF", self._toggle_autostart)
        _btn("⚙  CUSTOMISE ASSISTANT", self._open_customize)
        _btn("🎧  AUDIO DEVICES", self._open_audio_devices)
        _btn("🧠  MEMORY", self._open_memory_panel)
        _btn("🧩  PLUGINS", self._open_plugin_manager)
        _btn("⚙  PLUGIN SETTINGS", self._open_plugin_settings)
        _btn("🔒  UNLOCK PIN", self._set_unlock_pin)
        # The button is built here with the rest of the drawer; the panel behind
        # it — and the whole providers package — is imported on the click. The
        # drawer used to stutter for a measured 2.104 seconds because a state
        # check imported openwakeword while it was being built, and adding a
        # second thing that does that would undo the fix rather than repeat it.
        # "&&": a single & in a button label is Qt's shortcut marker, and it
        # was being drawn as an underscore — "ENGINE _PROVIDERS".
        _btn("🔌  ENGINE && PROVIDERS", self._open_providers)

        w.adjustSize()
        return w

    def _build_controls_drawer(self) -> QWidget:
        """The switches that get flicked every day, in their own panel."""
        w = HoloPanel("CONTROLS", "", parent=self.centralWidget())
        w.setObjectName("QuickDrawer")
        w.hide()
        lay = w.body
        lay.setSpacing(5)

        def _row(button, style=None):
            button.setFixedHeight(30)
            button.setFont(px_font(11, QFont.Weight.DemiBold, spacing=1.2))
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            if style:
                button.setStyleSheet(style)
            lay.addWidget(button)
            return button

        fs_btn = _row(QPushButton("⛶  FULLSCREEN  [F11]"), self._BTN_DIM)
        fs_btn.clicked.connect(self._toggle_fullscreen)

        self._brief_btn = _row(QPushButton())
        self._brief_btn.clicked.connect(self._toggle_brief)

        self._wake_btn = _row(QPushButton())
        self._wake_btn.clicked.connect(self._toggle_wake_word)
        self._wake_sleep_btn = _row(QPushButton())
        self._wake_sleep_btn.clicked.connect(self._tap_wake_manual)
        # Neutral until the real state lands from the background warm-up.
        self._wake_btn.setText("🎙  WAKE WORD")
        self._wake_btn.setStyleSheet(self._BTN_DIM)
        self._wake_sleep_btn.hide()

        self._ptt_btn = _row(QPushButton())
        self._ptt_btn.clicked.connect(self._toggle_ptt)
        self._refresh_talk_btns()

        self._hud_btn = _row(QPushButton())
        self._hud_btn.clicked.connect(self._toggle_hud_style)
        self._refresh_hud_btn()

        w.adjustSize()
        return w

    def _warm_wake_state(self) -> None:
        """Work out the wake-word state off the UI thread, once.

        It used to be resolved when the drawer opened, and that made opening the
        drawer take two seconds the first time — measured at 2.10s, all of it
        `import openwakeword` dragging in onnxruntime behind it. The button
        count had nothing to do with it; the Qt thread was simply waiting on an
        import. Afterwards the same check costs about a millisecond, so it only
        ever needed to happen somewhere other than in front of the user.
        """
        def work():
            try:
                self._wake_state()
            except Exception:
                pass
            self._wake_btns_sig.emit()
        threading.Thread(target=work, daemon=True, name="wake-state-warm").start()

    # ── Mark 58 Deck: open apps and weather, looked up off the UI thread ──────
    def _poll_apps(self) -> None:
        if self._apps_busy or not self.isVisible():
            return
        self._apps_busy = True

        def work():
            apps = []
            try:
                from core import appidentity, screenview
                from actions.window_control import _label
                own = appidentity.own_pids()
                seen = set()
                for row in screenview.taskbar_windows():
                    if row.get("pid") in own:
                        continue
                    name = _label(row)
                    if name.lower() in seen:
                        continue
                    seen.add(name.lower())
                    apps.append((name, bool(row.get("minimized"))))
            except Exception as e:
                print(f"[Deck] open apps not read: {type(e).__name__}: {e}")
            finally:
                self._apps_busy = False
            try:
                self._apps_sig.emit(apps)
            except RuntimeError:
                pass                       # the window was closed meanwhile
        threading.Thread(target=work, name="deck-apps", daemon=True).start()

    def _show_apps(self, apps: list) -> None:
        self._app_tiles.set_apps(apps)
        self._apps_panel.set_code(f"{len(apps)} OPEN" if apps else "")

    def _focus_app(self, name: str) -> None:
        def work():
            try:
                from actions.window_control import window_control
                print(f"[Deck] {window_control({'action': 'focus', 'app': name})[:120]}")
            except Exception as e:
                print(f"[Deck] could not bring {name} forward: {e}")
        threading.Thread(target=work, name="deck-focus", daemon=True).start()

    def _toggle_drawer(self, checked: bool):
        if checked:
            self._close_popups()
            self._close_controls()
            self._position_quick_drawer()
            self._quick_drawer.show()
            self._quick_drawer.raise_()
        else:
            self._quick_drawer.hide()

    def _toggle_controls(self, checked: bool):
        if checked:
            self._close_popups()
            self._close_setup()
            self._refresh_wake_btns()   # cheap now: the state was warmed at boot
            self._position_ctrl_drawer()
            self._ctrl_drawer.show()
            self._ctrl_drawer.raise_()
        else:
            self._ctrl_drawer.hide()

    def _close_setup(self):
        if hasattr(self, "_quick_drawer"):
            self._quick_drawer.hide()
        if hasattr(self, "_drawer_btn"):
            self._drawer_btn.setChecked(False)

    def _close_controls(self):
        if hasattr(self, "_ctrl_drawer"):
            self._ctrl_drawer.hide()
        if hasattr(self, "_ctrl_btn"):
            self._ctrl_btn.setChecked(False)

    def _place_drawer(self, drawer, left: int):
        _W = 250
        drawer.setFixedWidth(_W)
        drawer.adjustSize()
        cw = self.centralWidget()
        h = drawer.sizeHint().height()
        top_min = self._header.height() + 2 if hasattr(self, "_header") else 60
        if hasattr(self, "_dock"):
            bottom = self._dock.mapTo(cw, QPoint(0, 0)).y() + 6
            top = max(top_min, bottom - h)
        else:
            top = top_min
        left = max(12, min(left, cw.width() - _W - 12))
        drawer.setGeometry(left, top, _W, h)

    def _position_quick_drawer(self):
        if hasattr(self, "_quick_drawer"):
            left = 12
            try:
                left = self._drawer_btn.mapTo(self.centralWidget(), QPoint(0, 0)).x() - 8
            except Exception:
                pass
            self._place_drawer(self._quick_drawer, left)

    def _position_ctrl_drawer(self):
        # Under its own header button rather than under the other one's.
        if hasattr(self, "_ctrl_drawer"):
            left = 12
            try:
                left = max(12, self._ctrl_btn.mapTo(self.centralWidget(),
                                                    QPoint(0, 0)).x() - 8)
            except Exception:
                pass
            self._place_drawer(self._ctrl_drawer, left)

    def _build_input_row(self) -> QWidget:
        box = CommandFrame()
        row = QHBoxLayout(box)
        row.setContentsMargins(12, 0, 4, 0)
        row.setSpacing(6)
        prompt = QLabel("›")
        prompt.setFont(px_font(20, QFont.Weight.Light))
        prompt.setStyleSheet(f"color: {C.PRI}; background: transparent;")
        row.addWidget(prompt)

        self._input = QLineEdit()
        self._input.setPlaceholderText("Type a command or question…")
        self._input.setFont(px_font(13))
        self._input.setStyleSheet(f"""
            QLineEdit {{
                background: transparent; color: {C.WHITE};
                border: none; padding: 0;
                selection-background-color: {C.PRI_GHO};
            }}
        """)
        self._input.returnPressed.connect(self._send)
        row.addWidget(self._input, stretch=1)

        send = IconButton("send", 32)
        send.setToolTip("Send  [Enter]")
        send.clicked.connect(self._send)
        row.addWidget(send)
        return box

    def _build_content_panel(self) -> QWidget:
        """
        Panel below the HUD — shows search results, news, briefings, reviews.
        Hidden by default; appears when show_content() is called.
        """
        w = HoloPanel("BRIEFING", "")
        w.setObjectName("ContentPanel")
        w.hide()
        # The panel paints its own title and time; these stand in for the
        # labels that used to hold them, so everything that sets them still does.
        self._content_title_lbl = PanelText(w, "title")
        self._content_ts_lbl = PanelText(w, "code")

        dismiss = IconButton("close", 22)
        dismiss.setToolTip("Dismiss")
        dismiss.clicked.connect(w.hide)
        w.add_header_widget(dismiss)

        self._content_display = QTextEdit()
        self._content_display.setReadOnly(True)
        self._content_display.setFont(px_font(13))
        self._content_display.setMinimumHeight(60)
        self._content_display.setFrameShape(QFrame.Shape.NoFrame)
        self._content_display.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._content_display.setStyleSheet(f"""
            QTextEdit {{
                background: transparent;
                color: {C.TEXT};
                border: none;
                selection-background-color: {C.PRI_GHO};
            }}
        """ + scroll_css())
        w.body.addWidget(self._content_display)
        return w

    def _reveal_below_hud(self, panel: QWidget, want: int) -> None:
        """Show a panel under the HUD at a usable height.

        Checked every time, not only the first: showing the quiz gives the
        content panel a height of 0 while leaving it "visible", so the next
        search result, review or finished task landed in a panel nobody could
        see."""
        panel.show()
        split = self._center_split
        idx = split.indexOf(panel)
        sizes = split.sizes()
        if idx < 0 or sizes[idx] >= 60:
            return
        total = sum(sizes) or split.height()
        new = [0] * len(sizes)
        new[0] = max(total - want, 120)
        new[idx] = want
        split.setSizes(new)

    def _show_explain(self, spec):
        """Slot — Qt main thread. Show (or, with {"close": True}, clear) the
        floating explanation cards. Imported on first use: the cards cost
        nothing until somebody asks to have something explained."""
        try:
            board = getattr(self, "_explain_board", None)
            if board is None:
                from gui.explain import ExplainBoard
                board = self._explain_board = ExplainBoard(self)
            if isinstance(spec, dict) and spec.get("close"):
                board.close_all()
            else:
                board.show(spec if isinstance(spec, dict) else {})
        except Exception as e:        # cosmetic — never take the HUD down
            print(f"[Explain] {type(e).__name__}: {e}")

    def _show_content(self, title: str, text: str):
        """Slot — runs on Qt main thread. Updates and shows the content panel."""
        import time as _time
        # The panel opens below the head, so the head looks down at it. It is a
        # tiny thing that answers "did that land?" before you read a word.
        self.hud.glance(0.0, -0.85, hold=1.3)
        # Only the app's own label is upper-cased ("NEWS — …"); what follows the
        # dash is a search or a name in the user's language, and str.upper()
        # applies English rules to it (Turkish "istanbul" -> "ISTANBUL").
        label, dash, rest = str(title or "").partition(" — ")
        self._content_title_lbl.setText((label.upper() + dash + rest)[:48])
        self._content_ts_lbl.setText(_time.strftime("%H:%M:%S"))
        self._content_display.setPlainText(text)
        self._content_display.moveCursor(
            self._content_display.textCursor().MoveOperation.Start
        )
        self._reveal_below_hud(self._content_panel, 220)

    # ── the coding agent, live ───────────────────────────────────────────────
    # The panel under the head shows a coding job while it runs: what was asked,
    # the plan, every file with its state, and the steps as they happen. Drawn
    # from a snapshot the job publishes on every step, so this slot never reads
    # anything a worker thread is still changing.
    _JOB_STATES = {
        "waiting": ("TEXT_DIM", "○"), "writing": ("PRI", "✎"),
        "done": ("GREEN", "✓"), "fixing": ("ACC2", "↻"),
        "skipped": ("TEXT_DIM", "–"), "failed": ("RED", "✕"),
        "broken": ("RED", "!"),
    }
    _JOB_PHASES = ("reading", "planning", "writing", "checking", "testing")

    def _show_code_job(self, job: dict):
        """Slot — Qt main thread. Draws the coding agent's progress."""
        import time as _time
        if not job:
            return
        e = self._esc
        col = lambda name: getattr(C, name, C.TEXT)
        status = job.get("status", "")
        finished = job.get("finished")
        took = (finished or _time.time()) - job.get("started", _time.time())

        # Phase strip: where in the job it is, readable at a glance.
        strip = []
        phases = list(job.get("phases") or self._JOB_PHASES)
        here = phases.index(status) if status in phases else (
            len(phases) if finished else -1)
        for i, ph in enumerate(phases):
            c = C.GREEN if i < here else (C.PRI if i == here else C.TEXT_DIM)
            mark = "●" if i <= here else "○"
            strip.append(f'<span style="color:{c};">{mark} {ph.upper()}</span>')
        if finished:
            fin = C.GREEN if status == "done" else (C.RED if status == "failed" else C.ACC2)
            strip.append(f'<span style="color:{fin};"><b>● {e(status.upper())}</b></span>')

        parts = [f'<div style="color:{C.TEXT}; font-family:Courier New;">',
                 f'<div style="color:{C.TEXT_DIM};">{"  ".join(strip)}'
                 f'&nbsp;&nbsp;·&nbsp;&nbsp;{took:.0f}s</div>',
                 f'<div style="margin-top:6px;"><span style="color:{C.TEXT_DIM};">'
                 f'REQUEST&nbsp;</span>{e(job.get("request", ""))}</div>']
        if job.get("summary"):
            parts.append(
                f'<div style="color:{C.WHITE}; border-left:2px solid {C.PRI};'
                f' padding-left:8px; margin:8px 0;">{e(job["summary"])}</div>')
        files = job.get("files") or {}
        if files:
            parts.append(f'<div style="color:{C.TEXT_DIM}; margin-top:4px;">FILES</div>')
            for path, f in files.items():
                cname, mark = self._JOB_STATES.get(f.get("state", ""), ("TEXT_DIM", "·"))
                verb = "new " if f.get("action") == "create" else ""
                parts.append(
                    f'<div><span style="color:{col(cname)};">{mark}</span>&nbsp;'
                    f'<span style="color:{C.WHITE};">{e(path)}</span>&nbsp;'
                    f'<span style="color:{C.TEXT_DIM};">{verb}{e(f.get("what", ""))[:110]}'
                    f'</span></div>')
        # Newest first, so the latest step sits under the plan and the whole
        # state of the job is visible without scrolling in a 220-pixel panel.
        steps = job.get("steps") or []
        if steps:
            parts.append(f'<div style="color:{C.TEXT_DIM}; margin-top:8px;">'
                         f'STEPS — newest first</div>')
            for t, msg in reversed(steps[-14:]):
                parts.append(f'<div><span style="color:{C.TEXT_DIM};">{float(t):6.1f}s'
                             f'</span>&nbsp;{e(msg)}</div>')
        parts.append("</div>")

        # Only the app's own label is upper-cased — the folder name after the
        # dash is the user's, in their language (see _show_content).
        title = (f"CODE AGENT — {job.get('folder', '')} · {job.get('model', '')}")[:48]
        first = self._content_title_lbl.text() != title
        self._content_title_lbl.setText(title)
        self._content_ts_lbl.setText(_time.strftime("%H:%M:%S"))
        bar = self._content_display.verticalScrollBar()
        keep = 0 if first else bar.value()
        self._content_display.setHtml("".join(parts))
        # setHtml jumps to the top; put the reader back where they were.
        bar.setValue(keep)
        if first:
            self.hud.glance(0.0, -0.85, hold=1.3)
        self._reveal_below_hud(self._content_panel, 260)

    # ── the Studio: the code being written, at the side ──────────────────────
    def _show_studio(self, snap: dict) -> None:
        """Slot — Qt main thread. Opens the Studio and draws core/studio's snapshot."""
        if not snap:
            return
        panel = self._studio_panel
        opening = not panel.isVisible()
        panel.show_snapshot(snap)
        if opening:
            panel.show()
            self._fit_studio()
            QTimer.singleShot(0, self._update_connectors)
            QTimer.singleShot(30, self._fit_shell)

    def _toggle_studio(self) -> None:
        """F6: bring the Studio back (or put it away) once it has had something."""
        panel = self._studio_panel
        if panel.isVisible():
            panel.hide()
            self._on_studio_closed()
        elif panel._sid is not None:
            panel.show()
            self._fit_studio()
            QTimer.singleShot(0, self._update_connectors)

    def _on_studio_closed(self) -> None:
        self._fit_studio()
        QTimer.singleShot(30, self._fit_shell)
        QTimer.singleShot(0, self._update_connectors)

    def _fit_studio(self) -> None:
        """Size the Studio to what is left of the window. The HUD keeps a
        minimum width; if the two side columns and the Studio do not leave it
        that, the left column steps aside until the Studio is closed."""
        if not hasattr(self, "_studio_panel"):
            return
        panel, left = self._studio_panel, getattr(self, "_left_panel", None)
        right = getattr(self, "_right_panel", None)
        if not panel.isVisible():
            panel.setFixedWidth(0)
            if self._studio_hid_left and left is not None:
                left.show()
                self._studio_hid_left = False
            return
        W, MARGINS, GAP, HUD_MIN = self.width(), 20, 10, 320
        right_w = right.width() if right is not None else 0
        left_w = left.width() if left is not None else 0

        def room(with_left: bool) -> int:
            columns = 3 + (1 if with_left else 0)             # gaps between columns
            return (W - MARGINS - GAP * columns - right_w
                    - (left_w if with_left else 0) - HUD_MIN)

        if left is not None:
            # the left column was hidden by us: judge as if it were still there
            if room(True) < 360:
                if left.isVisible():
                    left.hide()
                    self._studio_hid_left = True
            elif self._studio_hid_left:
                left.show()
                self._studio_hid_left = False
        with_left = left is not None and left.isVisible()
        panel.setMinimumWidth(0)
        panel.setMaximumWidth(16777215)
        panel.setFixedWidth(max(240, min(580, int(W * 0.32), room(with_left))))

    # ── document review ──────────────────────────────────────────────────────
    # Rendered as rich text into the content panel that already exists, rather
    # than into a panel of its own. A review is read, not clicked, so QTextEdit
    # gives scrolling, selection and copy for nothing, and the HUD gains no
    # widget it has to lay out. Severity decides colour and order here because
    # that is presentation; the plugin supplies no styling and knows no palette,
    # which is also what lets a re-theme repaint a review correctly.

    # Severity is marked by a symbol and a colour, not by a word. The findings
    # themselves are in the user's language, and "[SERIOUS]" sitting inside a
    # Turkish sentence is the kind of seam this project tries not to have —
    # while translating the tag would mean a table per language, which is worse.
    # A shape carries it in every language, and shape plus colour still reads
    # for someone who cannot separate red from amber. What the marks mean
    # arrives the way everything else does: JARVIS says it out loud.
    _REVIEW_MARKS = {"serious": ("RED", "▲"), "caution": ("ACC2", "●"), "note": ("PRI_DIM", "·")}

    @staticmethod
    def _esc(s) -> str:
        return (str(s or "").replace("&", "&amp;").replace("<", "&lt;")
                .replace(">", "&gt;").replace("\n", "<br>"))

    def _show_review(self, title: str, summary: str, findings, unclear):
        """Slot — Qt main thread. Lays a document review into the content panel."""
        e = self._esc
        parts = [f'<div style="color:{C.TEXT}; font-family:{DISPLAY_CSS}; font-size:13px;">']

        if summary:
            parts.append(
                f'<div style="color:{C.WHITE}; border-left:2px solid {C.PRI};'
                f' padding-left:8px; margin-bottom:10px;">{e(summary)}</div>')

        for f in (findings or []):
            key, mark = self._REVIEW_MARKS.get(f.get("severity"), ("PRI_DIM", "·"))
            colour = getattr(C, key)
            parts.append(f'<div style="margin-bottom:11px;">')
            parts.append(
                f'<span style="color:{colour}; font-weight:bold;">{mark}</span> '
                f'<span style="color:{C.WHITE}; font-weight:bold;">'
                f'{e(f.get("heading"))}</span>')
            if f.get("detail"):
                parts.append(f'<div style="margin-left:12px;">{e(f["detail"])}</div>')
            if f.get("quote"):
                # The document's own wording, visually separated from the
                # explanation so the two are never mistaken for each other.
                parts.append(
                    f'<div style="margin-left:12px; color:{C.TEXT_DIM};'
                    f' border-left:1px solid {C.BORDER}; padding-left:7px;">'
                    f'&ldquo;{e(f["quote"])}&rdquo;</div>')
            if f.get("suggestion"):
                parts.append(
                    f'<div style="margin-left:12px; color:{C.PRI};">'
                    f'&rarr; {e(f["suggestion"])}</div>')
            parts.append('</div>')

        if unclear:
            parts.append(
                f'<div style="margin-top:6px; border-top:1px solid {C.BORDER};'
                f' padding-top:7px; color:{C.TEXT_MED};">'
                'The document does not settle:</div>')
            for u in unclear:
                parts.append(
                    f'<div style="margin-left:12px; color:{C.TEXT_MED};">'
                    f'&middot; {e(u)}</div>')
        parts.append('</div>')

        import time as _time
        self.hud.glance(0.0, -0.85, hold=1.3)
        # Left as written, not upper-cased. The other content-panel titles are
        # the app's own English labels, but this one is the document's name in
        # the user's language, and str.upper() applies English casing rules to
        # it: Turkish "Sözleşmesi" comes back "SÖZLEŞMESI", having lost the
        # dotted capital İ. Python has no locale-aware upper to reach for, and
        # imposing one language's rules on all of them is the bug, not the fix.
        self._content_title_lbl.setText((title or "Document")[:48])
        self._content_ts_lbl.setText(_time.strftime("%H:%M:%S"))
        self._content_display.setHtml("".join(parts))
        self._content_display.moveCursor(
            self._content_display.textCursor().MoveOperation.Start)
        self._reveal_below_hud(self._content_panel, 260)

    # ── quiz panel ───────────────────────────────────────────────────────────
    # An interactive twin of the content panel. The plugin only ever hands over
    # questions; everything about asking, marking and reporting happens here,
    # and the finished result is pushed back into the conversation the same way
    # a dropped file is — as a message JARVIS reads and responds to. That keeps
    # the tool call short (it returns the moment the board is up) and leaves the
    # talking to the assistant, in the user's own language.

    def _quiz_btn(self, text: str, primary: bool = False) -> QPushButton:
        b = QPushButton(text)
        b.setFont(px_font(12, QFont.Weight.DemiBold if primary else QFont.Weight.Normal,
                          spacing=1.0 if primary else 0.0))
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setMinimumHeight(30)
        b.setStyleSheet(btn_css("primary" if primary else "dim"))
        return b

    def _build_quiz_panel(self) -> QWidget:
        w = HoloPanel("QUIZ", "")
        w.setObjectName("QuizPanel")
        w.hide()
        self._quiz_title_lbl = PanelText(w, "title")
        self._quiz_count_lbl = PanelText(w, "code")

        quit_btn = IconButton("close", 22)
        quit_btn.setToolTip("Dismiss")
        quit_btn.clicked.connect(self._hide_quiz)
        w.add_header_widget(quit_btn)

        lay = w.body
        lay.setSpacing(8)

        self._quiz_q_lbl = QLabel("")
        self._quiz_q_lbl.setWordWrap(True)
        self._quiz_q_lbl.setFont(px_font(15))
        self._quiz_q_lbl.setStyleSheet(f"color: {C.WHITE}; background: transparent;")
        lay.addWidget(self._quiz_q_lbl)

        self._quiz_answers = QWidget()
        self._quiz_answers.setStyleSheet("background: transparent;")
        self._quiz_answers_lay = QVBoxLayout(self._quiz_answers)
        self._quiz_answers_lay.setContentsMargins(0, 2, 0, 0)
        self._quiz_answers_lay.setSpacing(5)
        lay.addWidget(self._quiz_answers)

        self._quiz_note_lbl = QLabel("")
        self._quiz_note_lbl.setWordWrap(True)
        self._quiz_note_lbl.setFont(px_font(12))
        self._quiz_note_lbl.setStyleSheet(f"color: {C.TEXT_MED}; background: transparent;")
        self._quiz_note_lbl.hide()
        lay.addWidget(self._quiz_note_lbl)

        foot = QHBoxLayout()
        foot.addStretch()
        self._quiz_next_btn = self._quiz_btn("NEXT  →", primary=True)
        self._quiz_next_btn.setFixedWidth(120)
        self._quiz_next_btn.clicked.connect(self._quiz_next)
        self._quiz_next_btn.hide()
        foot.addWidget(self._quiz_next_btn)
        lay.addLayout(foot)

        self._quiz = None
        return w

    def _show_quiz(self, topic: str, questions, grader=None):
        """Slot — Qt main thread. Puts a fresh quiz on the board."""
        if not questions:
            return
        self._quiz = {
            "topic": topic or "",
            "questions": list(questions),
            "grader": grader,
            "i": 0,
            "results": [],
            "answered": False,
        }
        self._quiz_title_lbl.setText((topic or "quiz").upper()[:48])
        self.hud.glance(0.0, -0.85, hold=1.3)
        self._reveal_below_hud(self._quiz_panel, 250)
        self._quiz_render()

    def _hide_quiz(self):
        self._quiz = None
        self._quiz_panel.hide()

    def _quiz_clear_answers(self):
        while self._quiz_answers_lay.count():
            item = self._quiz_answers_lay.takeAt(0)
            child = item.widget()
            if child is not None:
                child.setParent(None)
                child.deleteLater()

    def _quiz_render(self):
        q = self._quiz["questions"][self._quiz["i"]]
        n, total = self._quiz["i"] + 1, len(self._quiz["questions"])
        self._quiz_count_lbl.setText(f"{n} / {total}")
        self._quiz_q_lbl.setText(q.get("question", ""))
        self._quiz_note_lbl.hide()
        self._quiz_next_btn.hide()
        self._quiz["answered"] = False
        self._quiz_clear_answers()

        opts = q.get("options") or []
        if opts:
            for text in opts:
                b = self._quiz_btn("   " + text)
                b.clicked.connect(lambda _=False, t=text: self._quiz_submit(t))
                self._quiz_answers_lay.addWidget(b)
        else:
            row = QWidget(); row.setStyleSheet("background: transparent;")
            h = QHBoxLayout(row); h.setContentsMargins(0, 0, 0, 0); h.setSpacing(6)
            field = QLineEdit()
            field.setFont(hud_font(9))
            field.setPlaceholderText("your answer")
            field.setStyleSheet(f"""
                QLineEdit {{
                    background: {C.PANEL2}; color: {C.WHITE};
                    border: 1px solid {C.BORDER}; border-radius: 2px; padding: 4px 7px;
                }}
                QLineEdit:focus {{ border-color: {C.PRI_DIM}; }}
            """)
            send = self._quiz_btn("ANSWER", primary=True)
            send.setFixedWidth(90)
            field.returnPressed.connect(lambda: self._quiz_submit(field.text()))
            send.clicked.connect(lambda: self._quiz_submit(field.text()))
            h.addWidget(field, stretch=1)
            h.addWidget(send)
            self._quiz_answers_lay.addWidget(row)
            field.setFocus()

    def _quiz_submit(self, given: str):
        if self._quiz is None or self._quiz["answered"]:
            return
        self._quiz["answered"] = True
        q = self._quiz["questions"][self._quiz["i"]]
        grader = self._quiz.get("grader")
        verdict = None
        if callable(grader):
            try:
                verdict = grader(q, given)
            except Exception:
                verdict = None
        self._quiz["results"].append({
            "question": q.get("question", ""),
            "type": q.get("type", ""),
            "given": str(given or "").strip(),
            "answer": q.get("answer", ""),
            "correct": verdict,
        })

        for i in range(self._quiz_answers_lay.count()):
            wdg = self._quiz_answers_lay.itemAt(i).widget()
            if wdg is not None:
                wdg.setEnabled(False)

        if verdict is True:
            mark, colour = "✓  correct", C.GREEN
        elif verdict is False:
            mark, colour = "✕  " + str(q.get("answer", "")), C.RED
        else:
            # Open answers and near-miss gap-fills are JARVIS's to judge. Saying
            # so is honest; marking it wrong here would be a guess.
            mark, colour = "…  noted — I'll go over this one with you", C.ACC2
        note = q.get("note") or ""
        self._quiz_note_lbl.setText(mark + (("\n" + note) if note else ""))
        self._quiz_note_lbl.setStyleSheet(f"color: {colour}; background: transparent;")
        self._quiz_note_lbl.show()

        last = self._quiz["i"] >= len(self._quiz["questions"]) - 1
        self._quiz_next_btn.setText("FINISH  →" if last else "NEXT  →")
        self._quiz_next_btn.show()
        self._quiz_next_btn.setFocus()

    def _quiz_next(self):
        if self._quiz is None:
            return
        if self._quiz["i"] >= len(self._quiz["questions"]) - 1:
            self._quiz_finish()
        else:
            self._quiz["i"] += 1
            self._quiz_render()

    def _quiz_finish(self):
        if self._quiz is None:
            return
        topic = self._quiz["topic"]
        results = self._quiz["results"]
        right = sum(1 for r in results if r["correct"] is True)
        unsure = sum(1 for r in results if r["correct"] is None)
        total = len(results)
        self._quiz_panel.hide()
        self._quiz = None

        self._log.append_log(f"QUIZ: {topic or 'quiz'} — {right}/{total} correct")

        # Hand it back to JARVIS as a message, not as a tool return: the tool
        # call ended minutes ago. This is the same channel a dropped file uses.
        lines = [f"[QUIZ_DONE] topic={topic or 'general'} | "
                 f"auto-marked {right}/{total} correct"
                 + (f", {unsure} still need your marking" if unsure else "")]
        for i, r in enumerate(results, 1):
            state = ("correct" if r["correct"] is True
                     else "wrong" if r["correct"] is False else "NEEDS MARKING")
            lines.append(
                f"{i}. [{r['type']}] {r['question']} | they answered: "
                f"{r['given'] or '(blank)'} | expected: {r['answer']} | {state}")
        lines.append(
            "Mark every question flagged NEEDS MARKING yourself — accept an answer "
            "that means the same thing. Then tell them how they did in their own "
            "language: the score, what they got wrong and why, in a couple of "
            "sentences. Offer another round only if it fits. "
            "Remember something only if it would still matter next week — that they "
            "are working through a subject, or keep missing the same thing. A score "
            "from one session is not worth a memory, and a memory per quiz would "
            "bury the things that are.")
        msg = "\n".join(lines)
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(msg,), daemon=True).start()

    def _build_footer(self) -> QWidget:
        """The dock: status on the left, the round buttons in the middle,
        the shortcuts on the right. The two drawers are split by how often a
        thing is touched: the ones you set once behind SETUP, the everyday
        switches behind CONTROLS."""
        dock = Dock()
        self._dock = dock
        self._drawer_btn = dock.add_button(DockButton("gear", "SETUP"))
        self._drawer_btn.setCheckable(True)
        self._drawer_btn.setToolTip("Setup — things you set once")
        self._drawer_btn.clicked.connect(self._toggle_drawer)
        self._ctrl_btn = dock.add_button(DockButton("sliders", "CONTROLS"))
        self._ctrl_btn.setCheckable(True)
        self._ctrl_btn.setToolTip("Controls — the everyday switches")
        self._ctrl_btn.clicked.connect(self._toggle_controls)
        # everything else lives behind three buttons: STUDY, PLAY and TOOLS
        def off_bar(kind: str, label: str, tip: str, run) -> DockButton:
            b = DockButton(kind, label)
            b.setToolTip(tip)
            b.clicked.connect(run)
            return b
        dock.add_gap()
        self._dock_share_btn = dock.add_button(DockButton("share", "SHARE"))
        self._dock_share_btn.setCheckable(True)
        self._dock_share_btn.setToolTip("Share your screen — the assistant watches and comments  [F7]")
        self._dock_share_btn.clicked.connect(self._toggle_share)
        b = dock.add_button(DockButton("pilot", "PILOT"))
        b.setToolTip("Pilot mode — the AI takes the mouse. Esc twice or move the mouse to stop.")
        b.clicked.connect(self._ask_pilot)
        self._suit_btn = dock.add_button(DockButton("suit", "SUIT"))
        self._suit_btn.setCheckable(True)
        self._suit_btn.setToolTip("Connect or disconnect your Minecraft suit")
        self._suit_btn.clicked.connect(self._set_suit)
        self._ultron_btn = dock.add_button(DockButton("ultron", "JARVIS"))
        self._ultron_btn.setToolTip("Choose your assistant: JARVIS, Ultron, Friday or EV")
        self._ultron_btn.clicked.connect(self._open_ai_menu)
        self._view_btn = dock.add_button(DockButton("blob", "BLOB"))
        self._view_btn.setToolTip("Ultron's look: the neural blob or the burning face")
        self._view_btn.clicked.connect(self._toggle_ultron_view)
        dock.add_gap()
        self._debate_btn = off_bar("look", "ARGUE", "", self._toggle_debate)
        from core import switch_talk
        self._talk_btn = off_bar("look", "CHATS", "The assistants talk to each other when you switch: on or off",
                                 lambda _=False: self._toggle_switch_talk())
        self._talk_btn.setCheckable(True)
        self._talk_btn.setChecked(switch_talk.switch_talk_on())
        dock.add_group(DockButton("study", "STUDY"), [
            ("📝  Live notes", off_bar("study", "NOTES", "Explain something out loud and watch it become a diagram.",
                                      lambda _=False: self._on_notes("start", ""))),
            ("🎬  Video notes", off_bar("study", "VIDEO", "A YouTube video as key points, a mind map and flashcards.",
                                       lambda _=False: self._on_video("start", ""))),
            ("🗣  Learn a language", off_bar("study", "LEARN", "Lessons, words read aloud and practice.", self._show_tutor)),
            ("🔎  Explain my screen", off_bar("mark", "EXPLAIN", "Drag round something and it draws on it  [Ctrl+Shift+A]",
                                             self._pick_region)),
            ("📅  Today", off_bar("study", "TODAY", "Where your time went today", self._show_day)),
            ("📡  Give me an update", off_bar("center", "UPDATE", "A spoken rundown on screen",
                                             lambda _=False: self._ask_rundown())),
        ])
        dock.add_group(DockButton("fun", "PLAY"), [
            ("✋  Holo Lab", off_bar("holo", "HOLO", "Draw, build and play with holograms using your hands",
                                    lambda _=False: self._open_holo(""))),
            ("🎮  Game Pilot", off_bar("game", "GAME", "Plays, watches or studies your game", self._open_game_pilot)),
            ("🦾  Suit readings", off_bar("suit", "SUIT", "Your Minecraft suit: link, power, what is around you",
                                         lambda _=False: self._open_suit_panel())),
            ("🫧  Roamie Studio", off_bar("fun", "ROAMIE", "Designs, outfits, auras and tricks", self._open_roamie_picker)),
            ("⚔  Arguing", self._debate_btn),
            ("💬  Chats when switching", self._talk_btn),
            ("🧊  3D from camera", off_bar("cube", "3D", "Make a 3-D model from your camera", self._ask_camera_model)),
        ])
        dock.add_group(DockButton("tools", "TOOLS"), [
            ("⚛  Reactors", off_bar("look", "REACTOR", "Pick each assistant's reactor design",
                                    lambda _=False: self._open_reactors())),
            ("🎨  Appearance", off_bar("look", "LOOK", "Colour, centre, panels, motion", self._open_appearance)),
            ("🧠  Memory", off_bar("chip", "MEMORY", "What the assistant remembers", self._open_memory_panel)),
            ("🔌  Plugins", off_bar("plug", "PLUGINS", "Plugins", self._open_plugin_manager)),
            ("🛰  Command Center", off_bar("center", "COMMAND", "Everything in one place  [F9]",
                                          lambda _=False: self._open_command_center(""))),
            ("🔀  OmniRoute", off_bar("omni", "OMNI", "Connect the gateway and choose combos", self._open_omniroute)),
        ])
        self._sync_debate_btn()
        dock.add_gap()
        b = dock.add_button(DockButton("mini", "MINI"))
        b.setToolTip("Shrink to a small text chat  [Ctrl+Shift+M]")
        b.clicked.connect(lambda: self._set_size_mode("small"))
        self._fs_btn = dock.add_button(DockButton("expand", "SCREEN"))
        self._fs_btn.setToolTip("Fullscreen  [F11]")
        self._fs_btn.clicked.connect(self._toggle_fullscreen)
        dock.finish()
        QTimer.singleShot(400, self._sync_dock)
        self._status_strip = dock
        dock.set_right("F9 COMMAND")
        self._refresh_status_strip()
        return dock

    # ── Mark 58: modules, lines to the core, start-up, appearance ────────────
    def _modules(self):
        """(look key, panel, side) for every panel that stands round the core."""
        out = []
        for key, name in (("systems", "_sys_panel"), ("windows", "_apps_panel"),
                          ("network", "_net_panel"), ("status", "_status_panel"),
                          ("tasks", "_tasks_panel")):
            if hasattr(self, name):
                out.append((key, getattr(self, name), "left"))
        for name in ("_comm_panel", "_cmd_panel"):
            if hasattr(self, name):
                out.append(("", getattr(self, name), "right"))
        return out

    def _update_connectors(self) -> None:
        try:
            root = self.centralWidget()
            if not isinstance(root, HudRoot):
                return
            hud = self.hud
            showing = (LOOK.hud and hud.isVisible()
                       and self._hud_cam_stack.currentWidget() is hud)
            if not showing:
                root.set_geometry_hints([], None)
                hud.set_connectors([])
                return
            gx, gy, r = hud.core_geometry()
            off = hud.mapTo(root, QPoint(0, 0))
            cx, cy = gx + off.x(), gy + off.y()
            R = r * (1.18 if hud.hud_style == "deck" else 1.05)
            lines = []
            for _key, panel, side in self._modules():
                if not panel.isVisible() or panel.height() < 40:
                    continue
                n = panel.node_point()
                q = panel.mapTo(root, QPoint(int(n.x()), int(n.y())))
                lines.append(connector(QPointF(q), -1 if side == "left" else 1, cx, cy, R))
            root.set_geometry_hints(lines, (cx, cy, r))
            hud.set_connectors([[QPointF(pt.x() - off.x(), pt.y() - off.y()) for pt in l]
                                for l in lines])
        except Exception as e:
            print(f"[HUD] lines to the core not drawn: {e}")

    def _start_boot(self) -> None:
        try:
            self.hud.start_boot()
            i = 0
            for _key, panel, _side in self._modules():
                if panel.isVisible():
                    panel.start_reveal(180 + i * 120)
                    i += 1
        except Exception as e:
            print(f"[HUD] start-up build skipped: {e}")

    def _on_look_changed(self, key: str) -> None:
        self._fit_side_columns()
        root = self.centralWidget()
        root.update()
        for w in root.findChildren(QWidget):
            w.update()
        QTimer.singleShot(0, self._update_connectors)

    def _open_appearance(self) -> None:
        if self._appearance_overlay is not None:
            try:
                self._appearance_overlay.hide()
                self._appearance_overlay.deleteLater()
            except RuntimeError:
                pass
        self._close_setup()
        self._close_controls()
        cfg = _read_full_config()
        ov = AppearanceOverlay(self.hud.hud_style, cfg.get("ui_color", "") or DEFAULT_UI_COLOR,
                               parent=self.centralWidget())
        ov.centre_picked.connect(self._set_hud_style)
        ov.accent_picked.connect(self._set_accent)
        ov.custom_colour.connect(self._open_customize)
        ov.closed.connect(lambda o=ov: self._appearance_closed(o))
        self._appearance_overlay = ov
        self._centre_overlay(ov)

    def _appearance_closed(self, ov) -> None:
        self._appearance_overlay = None
        try:
            again = bool(ov.property("reopen"))
        except RuntimeError:
            again = False
        if again:
            QTimer.singleShot(0, self._open_appearance)

    def _set_hud_style(self, style: str) -> None:
        from memory.config_manager import save_hud_style
        save_hud_style(style)
        self.hud.hud_style = style
        self.hud.update()
        try:
            self._refresh_hud_btn()
        except Exception:
            pass
        self._sync_dock()
        QTimer.singleShot(0, self._update_connectors)

    # ── Ultron edition: dock actions ─────────────────────────────────────────
    def _run_tool_async(self, name: str, params: dict, speak: bool = False) -> None:
        """Run a tool on a worker thread (never on the Qt thread) and log what
        it said. `speak` hands the result to the assistant to say."""
        runner = self.tool_runner
        if runner is None:
            self._log.append_log(f"ERR: {name} — the assistant is still starting.")
            return

        def work():
            try:
                out = str(runner(name, params))
            except Exception as e:
                out = f"{name} failed: {e}"
            self._log_sig.emit(f"SYS: {out[:300]}")
            if speak and callable(self.say_cb):
                try:
                    self.say_cb(f"Tell the user briefly: {out[:400]}")
                except Exception:
                    pass
            self._dock_sync_sig.emit()
        threading.Thread(target=work, daemon=True, name=f"dock-{name}").start()

    # ── Ultron's own interface ───────────────────────────────────────────────
    def eventFilter(self, obj, ev):
        try:
            from PyQt6.QtCore import QEvent
            if ev.type() == QEvent.Type.Resize and obj is self.centralWidget():
                QTimer.singleShot(0, self._fit_shell)
        except Exception:
            pass
        return super().eventFilter(obj, ev)

    def _fit_shell(self) -> None:
        sh = self._ushell
        if sh is None or not sh.isVisible():
            return
        cw = self.centralWidget()
        w = cw.width()
        st = getattr(self, "_studio_panel", None)
        if st is not None and st.isVisible():
            w = max(320, st.mapTo(cw, st.rect().topLeft()).x() - 4)
        sh.setGeometry(0, 0, w, cw.height())

    def _set_ultron_shell(self, on: bool, style: str = "") -> None:
        """Ultron uses the same layout as JARVIS (in his red, with his own centrepiece).
        His earlier full-screen interface is still there: ultron_layout = "classic"."""
        try:
            from memory.config_manager import load_api_keys
            on = bool(on) and str(load_api_keys().get("ultron_layout") or "").lower() == "classic"
            if on:
                if self._ushell is None:
                    from gui.ultron_shell import UltronShell
                    sh = UltronShell(self.hud, self.centralWidget())
                    sh.command.connect(self._shell_command)
                    sh.vision_toggled.connect(self._toggle_share)
                    sh.mic_toggled.connect(self._toggle_mute)
                    sh.view_toggled.connect(self._toggle_ultron_view)
                    sh.stand_down.connect(self._shell_stand_down)
                    sh.menu_action.connect(self._shell_menu)
                    self._ushell = sh
                    # keep the chips current (OmniRoute, Roamies, Voice ID) while it is up
                    self._facts_tmr = QTimer(self)
                    self._facts_tmr.timeout.connect(
                        lambda: self._ushell.isVisible() and self._shell_facts(self._ushell))
                    self._facts_tmr.start(4000)
                sh = self._ushell
                sh.view = style if style in ("ublob", "uface") else sh.view
                sh.vision = bool(getattr(self, "_sharing", False))
                self._shell_facts(sh)
                if not sh.isVisible():
                    for name in ("_left_panel", "_right_panel"):
                        w = getattr(self, name, None)
                        if w is not None:
                            w.hide()
                    self.hud.setUpdatesEnabled(False)   # it is covered: stop painting it
                    sh.start()
                    self._keep_fx_on_top()
                    QTimer.singleShot(0, self._fit_shell)
                    QTimer.singleShot(50, self._fit_studio)
                    self._fit_shell()
            elif self._ushell is not None and self._ushell.isVisible():
                self._ushell.stop()
                for name in ("_left_panel", "_right_panel"):
                    w = getattr(self, name, None)
                    if w is not None:
                        w.show()
                self.hud.setUpdatesEnabled(True)
                self._keep_fx_on_top()
                QTimer.singleShot(0, self._fit_studio)
        except Exception as e:
            self._log.append_log(f"ERR: Ultron interface — {e}")

    def _shell_facts(self, sh) -> None:
        try:
            from core import omniroute
            st = omniroute.settings()
            if st.get("connected"):
                sh.model = f"OmniRoute · {st.get('main') or 'auto'}"
            else:
                from core import gemini
                sh.model = gemini.live_model().replace("models/", "")
        except Exception:
            pass
        try:
            from core import omniroute as _om
            sh.omni = bool(_om.settings().get("connected"))
        except Exception:
            pass
        sh.roamies = self._roamies_on()
        try:
            from memory.config_manager import get_input_device, get_plugin_config, get_voice
            sh.ears = get_input_device() or "Default microphone"
            sh.voice_name = f"Ultron ({get_voice()})"
            vid = get_plugin_config("voice_id")
            sh.voice_id = ("on" if vid.get("on") else "off") if vid.get("enrolled") else ""
        except Exception:
            pass

    def _shell_from_log(self, text: str) -> None:
        sh = self._ushell
        if sh is None:
            return
        t = str(text or "")
        name = (self._assistant_name or "").strip()
        if t.startswith("You:"):
            sh.add_line("you", t[4:].strip())
        elif name and t.startswith(name + ":"):
            sh.add_line("ultron", t[len(name) + 1:].strip())
        elif "not my creator's voice" in t:
            sh.alarm()
        elif "learning your voice…" in t:
            sh.voice_state = "learning " + t.rsplit("…", 1)[-1].strip()
        elif "I know your voice now" in t:
            sh.voice_state, sh.voice_id = "creator", "on"
        elif t.startswith("PILOT:"):
            sh.now_text = "Piloting your PC"
        elif "Pilot stopped" in t or "Pilot engaged" in t:
            sh.now_text = "Piloting your PC" if "engaged" in t else "Standby"
        elif t.startswith("SYS: Annotating"):
            sh.now_text = "Drawing on your screen"
        elif t.startswith("Website:") or t.startswith("3D:"):
            sh.now_text = t.split(":", 1)[1].strip()[:28] or "Building"
        elif t.startswith("Website ready") or "model ready" in t:
            sh.now_text = "Standby"

    def _shell_command(self, text: str) -> None:
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(text,), daemon=True).start()

    def _shell_stand_down(self) -> None:
        self._choose_ai("jarvis")

    def _shell_menu(self, key: str) -> None:
        if key.startswith("ai:"):
            self._choose_ai(key[3:])
            return
        if key == "holo":
            self._open_holo("")
        elif key == "command":
            self._open_command_center("")
        elif key == "game":
            self._open_game_pilot()
        elif key == "navigator":
            self._ask_navigator()
        elif key == "pilot":
            self._ask_pilot()
        elif key == "explain":
            self._pick_region()
        elif key == "model3d":
            self._ask_camera_model()
        elif key == "omni":
            self._open_omniroute()
        elif key == "buddy":
            self._f8_buddy()
        elif key == "voiceid":
            self._voice_id_enrol()
        elif key == "voiceid_off":
            self._run_tool_async("voice_id", {"action": "off"}, speak=False)
        elif key == "studio":
            self._toggle_studio()
            QTimer.singleShot(60, self._fit_shell)
        elif key == "setup":
            self._drawer_btn.setChecked(True)
            self._toggle_drawer(True)

    def _voice_id_enrol(self) -> None:
        """Learn the owner's voice: nothing to read — it listens to the next few
        seconds of ordinary speech (core/voiceid listen-once)."""
        self._run_tool_async("voice_id", {"action": "enrol"}, speak=False)
        self._log.append_log("SYS: Voice ID — just talk normally for a few seconds; I'm learning your voice.")

    def _roamies_on(self) -> bool:
        return self._roamies is not None and self._roamies.visible()

    def _start_roamies(self) -> bool:
        """The real Roamies companion, with this assistant as its brain. False
        when Qt WebEngine is missing (then the simple buddy stands in)."""
        if self._roamies is not None:
            if not self._roamies.visible():
                self._roamies.start()
            return True
        try:
            from gui import roamies_host
            if not roamies_host.available():
                return False
            h = roamies_host.RoamiesHost(self)
            h.message.connect(self._roamies_msg)
            h.ask_requested.connect(self._open_ask_beside_cursor)
            from memory.config_manager import get_plugin_config
            h.look = self._roamie_look()
            h.tint = self._roamie_tint()
            h.follow = bool(get_plugin_config("roamies").get("follow"))
            from core import custom_picture
            from plugins.persona import who
            url = custom_picture.data_url(who())
            if url:
                h.set_picture(url)
            h.extras = {k: v for k, v in get_plugin_config("roamies").items() if k in ("hat", "aura", "size")}
            self._roamies = h
            h.start()
            self._log.append_log("SYS: Roamies is running inside the assistant — F8 shows or hides it, "
                                 "Ctrl+Shift+Space asks beside the cursor.")
            return True
        except Exception as e:
            self._log.append_log(f"ERR: Roamies — {e}")
            self._roamies = None
            return False

    def _roamie_tint(self) -> str:
        """The speech bubble's colour: each assistant's own ('' keeps JARVIS's teal)."""
        me = self._current_ai()
        return "" if me == "jarvis" else {k: c for k, _, c, _ in self.ASSISTANTS}[me]

    def _roamie_look(self) -> str:
        """The design chosen for whichever assistant is on."""
        from plugins.persona import current_look
        return current_look()

    def _roamie_extra(self, key: str, value: str) -> None:
        from memory.config_manager import save_plugin_config
        save_plugin_config("roamies", {key: value})
        if self._start_roamies():
            self._roamies.set_extras({key: value})
            self._roamies.summon(show=True)

    def _roamie_timer(self, minutes: float) -> None:
        """A ring on the companion, and a spoken word when it runs out. 0 stops it."""
        if not self._start_roamies():
            return
        self._roamies.summon(show=True)
        self._roamies.timer(minutes)
        timer = getattr(self, "_focus_tmr", None)
        if timer is None:
            timer = self._focus_tmr = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(self._roamie_timer_done)
        timer.stop()
        if minutes > 0:
            timer.start(int(minutes * 60_000))
            self._log.append_log(f"SYS: Roamie timer set for {minutes:g} minutes.")

    def _roamie_timer_done(self) -> None:
        self._log.append_log("SYS: Roamie timer finished.")
        if callable(self.on_text_command):
            threading.Thread(target=self.on_text_command, daemon=True, args=(
                "My Roamie focus timer just finished. Tell me in one short cheerful sentence.",)).start()

    # ── the assistants arguing ──
    def _toggle_switch_talk(self) -> None:
        from core import switch_talk
        on = not switch_talk.switch_talk_on()
        switch_talk.set_switch_talk(on)
        self._talk_btn.setChecked(on)
        self._log.append_log(f"SYS: Chats when switching are {'on' if on else 'off'}.")

    def _sync_debate_btn(self) -> None:
        from core import debate
        on = debate.enabled()
        btn = getattr(self, "_debate_btn", None)
        if btn is None:
            return
        btn.setToolTip(f"Arguing is {'ON' if on else 'OFF'}: click to turn it {'off' if on else 'on'}. "
                       "When on, JARVIS, Ultron, Friday and EV pop up if they disagree.")
        btn.setCheckable(True)
        btn.setChecked(on)
        if not on and getattr(self, "_debate_view", None) is not None:
            self._debate_view.close_view()

    def _toggle_debate(self) -> None:
        from core import debate
        debate.set_enabled(not debate.enabled())
        self._log.append_log(f"SYS: Arguing is {'on' if debate.enabled() else 'off'}.")
        self._sync_debate_btn()

    def _start_debate(self, question: str, forced: bool) -> None:
        from core import debate
        if not forced and getattr(self, "_notes", None) is not None and self._notes.listening:
            return                                  # no arguing while the user is explaining
        if not forced and not (debate.enabled() and debate.worth_it(question)):
            return
        if not debate.may_start(forced):
            return

        def work():
            try:
                result = debate.run(question, debate.ask_model)
            except Exception as e:
                result = None
                self._log_sig.emit(f"ERR: debate — {e}")
            self._debate_done_sig.emit(result, forced)
        threading.Thread(target=work, daemon=True, name="debate").start()

    def _show_debate(self, result, forced: bool) -> None:
        from core import debate
        if not result:
            if forced:
                self._log.append_log("SYS: They couldn't be reached just now.")
            return
        if not forced and not (result["disagree"] and debate.enabled()):
            return                                  # they agree: nothing to interrupt for
        if self._debate_view is None:
            from gui.debate_view import DebateView
            self._debate_view = DebateView()
            self._debate_view.turned_off.connect(lambda: debate.enabled() and self._toggle_debate())
            self._debate_view.mic.connect(self._debate_mic)
        self._debate_view.play(result)

    def _debate_mic(self, closed: bool) -> None:
        """Mute while scripted voices play; only undo a mute we made ourselves."""
        if closed and not self._muted:
            self._debate_muted = True
            self._set_muted(True, "Microphone off while they talk.")
        elif not closed and getattr(self, "_debate_muted", False):
            self._debate_muted = False
            self._set_muted(False, "Microphone back on.")

    def _show_tutor(self) -> None:
        if self._tutor is None:
            from gui.tutor_panel import TutorPanel
            self._tutor = TutorPanel()
            self._tutor.converse.connect(self._mini_ask)
        else:
            self._tutor.show_lesson()
        self._tutor.show()
        self._tutor.raise_()

    def _on_notes(self, action: str, text: str) -> None:
        if action == "heard":
            from core import screennotes
            if screennotes.asked(text):
                action, text = "screen", ""           # "read my screen" needs nothing else
        if action in ("heard", "hearing"):
            if self._notes is not None:
                (self._notes.heard if action == "heard" else self._notes.hearing)(text)
            return
        if self._notes is None:
            from gui.notes_panel import NotesPanel
            self._notes = NotesPanel(on_screen=True)
            self._notes.say_aloud = lambda words: self.say_cb and self.say_cb(words)
        if action in ("screen", "text"):
            self._notes.read_screen(text if action == "text" else "")
        elif action == "start":
            self._notes.start(text)
        elif action == "check":
            if self._notes.overlay is None or not self._notes.overlay.visible():
                self._notes.show()
            self._notes.check()
        elif action == "save":
            self._notes.save()
        elif action == "stop":
            self._notes.stop()

    def _on_video(self, action: str, text: str) -> None:
        if self._video_notes is None:
            from gui.video_notes import VideoPanel
            self._video_notes = VideoPanel(say=lambda words: self.say_cb and self.say_cb(words))
        panel = self._video_notes
        if action == "ask":
            panel.show()
            panel.question_about(text)
        elif action == "cards":
            panel.keep()
        elif action == "save":
            panel.save()
        else:
            panel.show()
            panel.raise_()
            if not text:
                clip = QApplication.clipboard().text().strip()
                from core import videostudy
                if videostudy.video_url(clip):
                    panel.link.setText(clip)           # ready to press Enter
            else:
                panel.start(text)

    def _show_day(self) -> None:
        from core import insights
        self._content_sig.emit("Your day", insights.report(1))

    # ── mini mode ──
    def _setup_mini(self) -> None:
        self._mini, self._mini_quiet = None, False
        self._in_mini, self._mini_watching = False, False
        self.on_mini_watch = None                  # main: start/stop the silent screen view
        from core.videowatch import Manners
        self._video, self._toast = Manners(), None
        self._away_mode, self._away_roamie = None, False     # what stepped aside for full screen
        self._hotkey_down = False
        if sys.platform != "win32":
            sc = QShortcut(QKeySequence("Ctrl+Shift+M"), self)
            sc.activated.connect(lambda: self._set_size_mode("small"))
        self._mini_tmr = QTimer(self)
        self._mini_tmr.timeout.connect(self._mini_tick)
        self._mini_tmr.start(120)
        from core import alerts, insights
        insights.start()
        alerts.start()
        self._mini_ticks = 0

    def _mini_tick(self) -> None:
        """Windows: the hotkey works from any program, and a game or fullscreen video shrinks us."""
        if sys.platform != "win32":
            return
        try:
            from plugins import _uia
            down = all(_uia.key_down(vk) for vk in (0x11, 0x10, 0x4D))     # Ctrl, Shift, M
        except Exception:
            down = False
        if down and not self._hotkey_down:
            self._set_size_mode("full" if self._in_mini else "small")
        self._hotkey_down = down
        self._mini_ticks += 1
        if self._mini_ticks % 12:
            return
        if self._in_mini and self._mini is not None:
            self._refresh_mini_identity()
        from core import videowatch
        from gui.mini_chat import fullscreen_app
        full = fullscreen_app()
        self._screen_step(full, videowatch.status(full))

    def _screen_step(self, full: bool | None, playback: str | None) -> None:
        """A full screen VIDEO started: everything of ours that floats disappears until it ends.
        Other full screen programs, and ordinary use, leave it alone."""
        if full is None:                        # our own window is in front: nothing has changed
            return
        step = self._video.update(full, playback)
        if step == "start":
            self._go_away()
        if step:
            self._video_step(step)
        if step == "end":
            self._come_back()

    def _go_away(self) -> None:
        showing = self._in_mini and self._mini is not None and self._mini.isVisible()
        self._away_mode = self._mini.mode if showing else None
        if self._mini is not None:
            self._mini.hide()
        if self._toast is not None:
            self._toast.hide()
        self._apply_mini_watch(False)            # no need to see a film frame by frame
        self._away_roamie = self._roamies_on()
        if self._away_roamie:
            self._roamies.stop()

    def _come_back(self) -> None:
        if self._toast is not None:
            self._toast.hide()
        mode, self._away_mode = self._away_mode, None
        if mode and not self.isVisible():        # unless the full window was opened meanwhile
            self._set_size_mode(mode, keep_video=True)
        elif mode is None and self._in_mini and self._mini is not None:
            self._mini.hide()                    # it was only up for a pause
        if self._away_roamie:
            self._away_roamie = False
            self._start_roamies()

    def _video_step(self, step: str) -> None:
        """Only with "say enjoy watching" on: a word as the video starts, and the bubble while paused."""
        if not self._mini_prefs()["cheer"]:
            return
        if step == "start":
            self._video_say("Enjoy watching! 🍿 The moment you pause, I'll be right here.", hide_after=4000)
        elif step == "pause" and self._away_mode:
            self._set_size_mode("bubble", keep_video=True)
            self._video_say("Paused. Need anything?")
        elif step == "resume":
            self._video_hide()

    def _video_say(self, text: str, hide_after: int = 0) -> None:
        from gui.mini_chat import Toast
        if self._toast is None:
            self._toast = Toast()
        if self._mini is not None:
            beside, color = self._mini.geometry(), self._mini.color
        else:                                        # never been small: the screen's corner
            area = QApplication.primaryScreen().availableGeometry()
            beside, color = QRect(area.right() - 110, area.bottom() - 100, 96, 96), "#3fd0ff"
        self._toast.say(text, beside, color)
        if not self._mini_quiet and callable(self.on_text_command):
            threading.Thread(target=self.on_text_command, daemon=True,
                             args=(f"Say only this, then stop: {text}",)).start()
        if hide_after:
            QTimer.singleShot(hide_after, lambda: self._video.state == "watching" and self._video_hide())

    def _video_hide(self) -> None:
        self._apply_mini_watch(False)
        if self._toast is not None:
            self._toast.hide()
        if self._mini is not None:
            self._mini.hide()

    def _set_size_mode(self, mode: str, keep_video: bool = False) -> None:
        if not keep_video:                       # the user chose a size: leave it be for this video
            self._away_mode = None
            self._video.hold()
            if self._toast is not None:
                self._toast.hide()
        if mode == "full":
            if self._mini is not None:
                self._mini.hide()
            self._mini_quiet = self._in_mini = False
            self._apply_mini_watch(False)
            self.showNormal()
            self.raise_()
            self.activateWindow()
            return
        if self._mini is None:
            from gui.mini_chat import MiniChat
            self._mini = MiniChat()
            self._mini.asked.connect(self._mini_ask)
            self._mini.notes_wanted.connect(lambda text: self._on_notes("text" if text else "screen", text))
            self._mini.mode_wanted.connect(self._set_size_mode)
            self._mini.speak_wanted.connect(lambda on: self._set_mini_option("speak", on))
            self._mini.watch_wanted.connect(lambda on: self._set_mini_option("watch", on))
            self._mini.cheer_wanted.connect(lambda on: self._set_mini_option("cheer", on))
            self._log_sig.connect(self._mini.feed)
        self._mini_identity = None
        self._refresh_mini_identity()
        self._in_mini = True
        self._apply_mini_prefs()
        self._mini.show_mode(mode)
        self.hide()

    def _mini_scene(self, kind: str) -> None:
        """Switching assistants while tiny: the scene plays on the little window."""
        from gui.cinema import SHOWS
        from gui.mini_scene import scene_for
        from memory.config_manager import get_plugin_config
        try:
            key = scene_for(kind)
            name, colour = SHOWS[key][:2]
            me = "nova" if key == "nova" else key
            look = (get_plugin_config("roamies").get(f"style_{me}")
                    or {"ultron": "ultren", "nova": "zigzag"}.get(me, me))
            if look == "custom":
                from core import custom_picture
                face = custom_picture.path_for(me)
            else:
                face = self._look_picture(look)

            def change():                            # hidden behind the scene
                self._mini.set_assistant("EV" if key == "nova" else name.title(), colour)
                self._mini.set_face(face)
                self._mini_identity = None           # the next check confirms it
            self._mini_hold = time.monotonic() + 8
            from core import banter
            words = banter.latest[1] if banter.latest[0] == me else ""
            self._mini.play_scene(kind, face, change, words)
        except Exception as e:
            print(f"[Takeover] mini scene: {e}")

    def _refresh_mini_identity(self) -> None:
        """Name, colour and Roamie of whoever is on now: the assistant can change while tiny."""
        from plugins.persona import current_look, who
        from core import handover
        if handover.leaving or time.monotonic() < getattr(self, "_mini_hold", 0.0):
            return                                   # a switch is still being saved
        name = "Ultron" if who() == "ultron" else (self._assistant_name or "JARVIS")
        identity = (name, current_look())
        if identity == self._mini_identity:
            return
        self._mini_identity = identity
        colour = {"ultron": "#ff3b3b", "ev": "#e45cff", "friday": "#ff9d2e",
                  "vision & wanda": "#ffc21a"}.get(name.strip().lower(), "#3fd0ff")
        self._mini.set_assistant(name, colour)
        self._mini.set_face(self._look_picture(identity[1]))

    def _look_picture(self, look: str):
        if look == "custom":
            from core import custom_picture
            from plugins.persona import who
            return custom_picture.path_for(who())
        return Path(__file__).resolve().parent.parent / "assets" / "roamie_designs" / f"{look}.png"

    def _mini_prefs(self) -> dict:
        from memory.config_manager import get_plugin_config
        saved = get_plugin_config("mini")
        return {"speak": bool(saved.get("speak", False)), "watch": bool(saved.get("watch", True)),
                "cheer": bool(saved.get("cheer", False))}

    def _set_mini_option(self, key: str, on: bool) -> None:
        from memory.config_manager import save_plugin_config
        save_plugin_config("mini", {key: bool(on)})
        if key == "cheer":                        # only about videos: leave voice and screen alone
            if not on and self._toast is not None:
                self._toast.hide()
            if self._mini is not None:
                self._mini.set_cheer(bool(on))
            return
        if self._in_mini:
            self._apply_mini_prefs()

    def _apply_mini_prefs(self) -> None:
        prefs = self._mini_prefs()
        self._mini_quiet = not prefs["speak"]
        self._apply_mini_watch(prefs["watch"])
        if self._mini is not None:
            self._mini.set_toggles(prefs["speak"], self._mini_watching)
            self._mini.set_cheer(prefs["cheer"])

    def _apply_mini_watch(self, on: bool) -> None:
        if on == self._mini_watching:
            return
        if not callable(self.on_mini_watch):
            self._mini_watching = False            # no assistant engine to see with
            return
        self.on_mini_watch(on)
        self._mini_watching = on

    def _mini_ask(self, text: str) -> None:
        if callable(self.on_text_command):
            threading.Thread(target=self.on_text_command, args=(text,), daemon=True).start()

    def _mini_avoid(self, rects: list) -> None:
        if self._mini is not None:
            self._mini.avoid(rects)

    def _open_roamie_picker(self) -> None:
        from gui.roamie_picker import RoamiePicker
        from memory.config_manager import get_plugin_config, save_plugin_config
        from plugins import persona

        def pick(name: str) -> None:
            persona.wear(name)
            if self._start_roamies():
                self._roamies.set_look(name)
                self._roamies.summon(show=True)

        def follow(on: bool) -> None:
            save_plugin_config("roamies", {"follow": bool(on)})
            if self._roamies is not None:
                self._roamies.set_follow(on)

        def trick(name: str) -> None:
            if self._start_roamies():
                self._roamies.summon(show=True)
                self._roamies.trick(name)

        saved = get_plugin_config("roamies")
        def picture() -> None:
            from PyQt6.QtWidgets import QFileDialog
            source, _ = QFileDialog.getOpenFileName(self, "Choose a picture for your Roamie", "",
                                                    "Pictures (*.png *.jpg *.jpeg *.webp)")
            if not source:
                return
            from core import custom_picture
            try:
                custom_picture.save(source, persona.who())
            except Exception as e:
                self._log.append_log(f"ERR: that picture could not be used: {e}")
                return
            persona.wear("custom")
            if self._start_roamies():
                self._roamies.set_picture(custom_picture.data_url(persona.who()))
                self._roamies.set_look("custom")
                self._roamies.summon(show=True)

        self._picker = RoamiePicker(
            self, persona.current_look(), bool(saved.get("follow")), pick, follow, extras=saved,
            on_hat=lambda v: self._roamie_extra("hat", v), on_aura=lambda v: self._roamie_extra("aura", v),
            on_picture=picture, on_trick=trick, on_timer=self._roamie_timer, on_size=lambda v: self._roamie_extra("size", v))
        self._picker.show()
        self._picker.raise_()

    def _roamies_msg(self, msg: dict) -> None:
        t = str(msg.get("type") or "")
        if t == "answer":
            text = str(msg.get("text") or "").strip()
            if text and str(msg.get("id") or "").startswith("jarvis-ask") and self.on_text_command:
                threading.Thread(target=self.on_text_command, args=(text,), daemon=True).start()
        elif t == "menu" and msg.get("id") == "stop":
            if callable(self.on_interrupt):
                try:
                    self.on_interrupt()
                except Exception:
                    pass
        elif t == "open_link":
            url = str(msg.get("url") or "")
            if url.startswith(("http://", "https://")):
                import webbrowser
                webbrowser.open(url)
        elif t == "quiz_done":
            self._log.append_log(f"SYS: Quiz finished — answers {msg.get('picks')}")

    def _on_roamies_cmd(self, cmd) -> None:
        cmd = dict(cmd or {})
        if "show" in cmd:
            self._save_roamie(bool(cmd["show"]))
            if cmd["show"]:
                if not self._start_roamies():
                    self._set_buddy(True)
                else:
                    self._roamies.summon(show=True)
            elif self._roamies is not None:
                self._roamies.stop()
            return
        if not self._start_roamies():
            self._log.append_log("SYS: Roamies needs PyQt6-WebEngine (pip install PyQt6-WebEngine).")
            return
        if cmd.get("thinking"):
            self._roamies.thinking()
        elif cmd.get("stop_thinking"):
            self._roamies._stop_thinking()
        elif "draw" in cmd:
            self._roamies.draw(cmd["draw"])
        elif "draw_screen" in cmd:
            spec = cmd["draw_screen"]
            try:
                from gui.annotate import screen_for
                mon = dict(spec.get("monitor") or {})
                if mon:
                    scr, _k = screen_for(mon)
                    n = 12 if "seg" in spec else len(spec.get("beats") or [])   # more may follow
                    self._roamies.pin_to(scr, 60.0 + 25.0 * n)
            except Exception:
                pass
            out = self._to_qt_beats(spec)
            out["fast"], out["slow"] = bool(spec.get("fast")), bool(spec.get("slow"))
            for key in ("id", "seg", "last"):       # one drawing arriving a part at a time
                if key in spec:
                    out[key] = spec[key]
            self._roamies.draw(out)
        elif cmd.get("clear"):
            self._roamies.clear()
        elif "look" in cmd:
            self._roamies.set_look(str(cmd["look"]))
        elif "extras" in cmd:
            if self._start_roamies():
                self._roamies.set_extras(cmd["extras"])
        elif "trick" in cmd:
            if self._start_roamies():
                self._roamies.summon(show=True)
                self._roamies.trick(cmd["trick"])
        elif "timer" in cmd:
            self._roamie_timer(float(cmd["timer"]))
        elif "follow" in cmd:
            self._roamies.set_follow(bool(cmd["follow"]))

    def _open_karaoke(self, lines, cb) -> None:
        try:
            from gui.karaoke import KaraokeDialog
            from gui.theme import C
            dlg = KaraokeDialog(list(lines), C.PRI, self)
            self._karaoke = dlg

            def finished(ok, cb=cb):
                self._karaoke = None
                try:
                    cb(bool(ok))
                except Exception:
                    pass
            dlg.read_done.connect(finished)
            dlg.show()
            dlg.raise_()
        except Exception as e:
            self._log.append_log(f"ERR: Voice ID read-along — {e}")
            try:
                cb(False)
            except Exception:
                pass

    def _wrap_text_command(self, cb):
        """A typed command: drawings go to the drawing tools directly (fast, and
        never 'described instead of drawn'); anything else to the assistant."""
        def send(text: str):
            try:
                from core import draw_router
                hit = draw_router.match(text)
            except Exception:
                hit = None
            if hit and self.tool_runner is not None:
                tool, params = hit
                self._log_sig.emit(f"SYS: Drawing — {text[:80]}")
                try:
                    out = str(self.tool_runner(tool, params))
                    self._log_sig.emit(f"SYS: {out[:200]}")
                except Exception as e:
                    self._log_sig.emit(f"ERR: drawing — {e}")
                    cb(text)
                return
            cb(text)
        return send

    def _open_reactors(self) -> None:
        from gui.reactor_picker import ReactorPicker
        if self._reactors is None:
            self._reactors = ReactorPicker(self._current_ai())
        else:
            self._reactors.show_for(self._current_ai())
        self._reactors.show()
        self._reactors.raise_()

    def _open_suit_panel(self) -> None:
        from gui.suit_panel import SuitPanel
        if self._suit_panel is None:
            self._suit_panel = SuitPanel(self._current_ai())
            self._suit_panel.toggled.connect(self._set_suit)
        self._suit_panel.show_for(self._current_ai())
        self._suit_panel.show()
        self._suit_panel.raise_()

    def _set_suit(self, on: bool) -> None:
        """Connect or disconnect the suit. The work is done off the screen's thread."""
        from core import suitlink
        self._suit_btn.setChecked(on)
        if on:
            self._open_suit_panel()

        def work():
            try:
                said = suitlink.connect() if on else suitlink.disconnect()
            except Exception as e:
                said = f"The suit link had a problem: {e}"
            self._log_sig.emit(f"SYS: {said}")
        threading.Thread(target=work, daemon=True, name="suit-switch").start()

    def _ask_rundown(self) -> None:
        """The menu entry: gather off the screen's thread, then show."""
        def work():
            from core import rundown
            self._rundown_sig.emit(rundown.gather())
        threading.Thread(target=work, daemon=True, name="rundown").start()

    def _show_rundown(self, data) -> None:
        """The update screen over the whole window, in the colours of whoever is on."""
        if self._rundown is not None:
            self._rundown.close_view(now=data is not None)     # a new one replaces it at once
        if data is None:
            return
        try:
            from gui.rundown_view import RundownView
            if self._in_mini or self.isMinimized() or not self.isVisible():
                self._set_size_mode("full")
            # inside the main screen's centre; only Ultron's old full-screen layout needs its own page
            shell = self._ushell
            if shell is not None and shell.isVisible():
                stage = shell
            else:
                stage = self.hud
                self._hud_cam_stack.setCurrentWidget(self.hud)
            view = self._rundown = RundownView(stage, self._current_ai(), data, self._rundown_player)
            view.act.connect(self._mini_ask)
            view.closed.connect(lambda v=view: self._rundown is v and setattr(self, "_rundown", None))
        except Exception as e:
            self._log.append_log(f"ERR: Update screen — {e}")

    def _on_dossier(self, msg: dict) -> None:
        """"What do we know about …?": the scene opens over this same window and is fed step by step."""
        view = self._dossier
        if "listen" in msg and (self._in_mini or self.isMinimized() or not self.isVisible()):
            return                                            # the small window is left alone until there is something to show
        if view is None:
            if not ({"listen", "think", "show"} & msg.keys()):
                return
            try:
                from gui.dossier_view import DossierView
                if self._in_mini or self.isMinimized() or not self.isVisible():
                    self._set_size_mode("full")
                if self._rundown is not None:
                    self._rundown.close_view(now=True)
                view = self._dossier = DossierView(self.centralWidget(), self._current_ai(), self._rundown_player, self.hud)
                view.closed.connect(lambda v=view: self._dossier is v and setattr(self, "_dossier", None))
            except Exception as e:
                self._log.append_log(f"ERR: File screen — {e}")
                return
        view.feed(msg)

    def _play_takeover_fx(self, kind: str) -> None:
        """Ultron seizing JARVIS (kind='ultron'), or JARVIS taking back (kind='jarvis')."""
        if self._in_mini and self._mini is not None and self._mini.isVisible():
            self._mini_scene(kind)
            return
        try:
            from core import handover
            from gui.cinema import CinemaFX
            from gui.takeover_fx import TakeoverFX
            cw = self.centralWidget()
            if self._fx is not None:
                try:
                    self._fx.hide()
                    self._fx.deleteLater()
                except RuntimeError:
                    pass
            came = handover.came_from
            if kind == "ultron":                        # he takes over whoever is on
                self._fx = TakeoverFX(cw, "takeover", cw.grab(), came)
            elif came == "ultron":                      # and they take themselves back
                self._fx = TakeoverFX(cw, "restore", cw.grab(), "jarvis" if kind.startswith("jarvis") else kind)
            else:
                self._fx = CinemaFX(cw, kind, cw.grab())
            self._fx.finished.connect(lambda: setattr(self, "_fx", None))
            self._fx.start()
        except Exception as e:
            print(f"[Takeover] scene: {e}")

    def _keep_fx_on_top(self) -> None:
        try:
            if self._fx is not None and self._fx.isVisible():
                self._fx.raise_()
        except RuntimeError:
            self._fx = None

    def _pilot_visual(self, on: bool) -> None:
        """While the AI pilots: its cursor is blue (JARVIS) or red (Ultron), with an aura."""
        try:
            from core import pilot_cursor
            from memory.config_manager import get_plugin_config
            ultron = bool(get_plugin_config("ultron_takeover").get("active"))
            color = "#ff2030" if ultron else "#1e90ff"
            if self._ushell is not None:
                self._ushell.pilot = bool(on)
            if on:
                if self._aura is None:
                    from gui.pilot_aura import PilotAura
                    self._aura = PilotAura()
                self._aura.start(color)
                pilot_cursor.colour(color)
            else:
                if self._aura is not None:
                    self._aura.stop()
                pilot_cursor.restore()
        except Exception as e:
            print(f"[Pilot] cursor visual: {e}")

    def _save_roamie(self, on: bool) -> None:
        try:
            from memory.config_manager import save_plugin_config
            save_plugin_config("roamie", {"on": bool(on)})
        except Exception:
            pass

    def _open_ask_beside_cursor(self) -> None:
        if self._start_roamies():
            self._roamies.open_ask(self._assistant_name or "JARVIS")
            return
        self._set_buddy(True)
        if self._buddy is not None:
            self._buddy.open_ask()

    def _f8_buddy(self) -> None:
        if self._roamies_on():
            # F8 puts Roamies away, and it stays away after a restart until F8 again.
            self._roamies.stop()
            self._save_roamie(False)
            return
        if self._start_roamies():
            self._save_roamie(True)
            self._roamies.summon(show=True)
            return
        self._set_buddy(self._buddy is None or not self._buddy.isVisible())

    def _to_qt_beats(self, spec: dict) -> dict:
        """Beats whose places are in core/screenview's mouse coordinates → Qt's
        global coordinates, which is what the Roamies page draws in."""
        from gui.annotate import screen_for
        mon = dict(spec.get("monitor") or {})
        scr, k = screen_for(mon) if mon else (None, 1.0)
        k = k or 1.0
        gx0 = scr.geometry().x() if scr else 0
        gy0 = scr.geometry().y() if scr else 0
        ml, mt = mon.get("left", 0), mon.get("top", 0)
        gw = scr.geometry().width() if scr else 1e9
        gh = scr.geometry().height() if scr else 1e9

        def conv(x, y):
            # on the target screen, never off its edges
            qx, qy = (x - ml) / k, (y - mt) / k
            return [gx0 + min(max(qx, 2.0), gw - 2.0), gy0 + min(max(qy, 2.0), gh - 2.0)]

        def conv_rect(l, t, w, h):
            w, h = max(6.0, w / k), max(6.0, h / k)
            w, h = min(w, gw - 4.0), min(h, gh - 4.0)
            qx = min(max((l - ml) / k, 2.0), gw - w - 2.0)
            qy = min(max((t - mt) / k, 2.0), gh - h - 2.0)
            return [gx0 + qx, gy0 + qy, w, h]
        out = []
        for b in spec.get("beats") or []:
            marks = []
            for m in b.get("marks") or []:
                m = dict(m)
                for key in ("at", "to", "tie"):
                    p = m.get(key)
                    if isinstance(p, dict) and isinstance(p.get("rect"), list) and len(p["rect"]) == 4:
                        l, t, w, h = (float(v) for v in p["rect"])
                        m[key] = {**p, "rect": conv_rect(l, t, w, h)}
                if isinstance(m.get("points"), list):
                    m["points"] = [conv(float(q[0]), float(q[1])) for q in m["points"]]
                marks.append(m)
            out.append({**b, "marks": marks})
        return {"beats": out}

    def _roamies_draw_annotations(self, spec: dict) -> bool:
        """Screen annotations drawn by Roamies' own renderer. False if it can't."""
        if not self._start_roamies():
            return False
        from gui.annotate import screen_for
        mon = dict(spec.get("monitor") or {})
        scr, k = screen_for(mon) if mon else (None, 1.0)
        gx0 = scr.geometry().x() if scr else 0
        gy0 = scr.geometry().y() if scr else 0
        kinds = {"circle": "ring", "box": "frame", "underline": "underline",
                 "spot": "spotlight", "arrow": "point"}
        walk = bool(spec.get("walkthrough"))
        steps: dict[int, list] = {}
        for m in spec.get("marks") or []:
            l, t, w, h = (float(v) for v in m.get("rect") or (0, 0, 0, 0))
            rect = [gx0 + (l - mon.get("left", 0)) / k, gy0 + (t - mon.get("top", 0)) / k, w / k, h / k]
            label = str(m.get("label") or "")
            mk = {"kind": kinds.get(str(m.get("kind")), "ring"), "at": {"rect": rect, "role": "", "name": label}}
            if label:
                mk["label"] = label if len(label) <= 40 else label[:39] + "…"
            steps.setdefault(int(m.get("step") or 1), []).append((mk, label))
        order = sorted(steps)
        if walk:
            beats = [{"say": " ".join(lab for _, lab in steps[n] if lab) or f"Step {i + 1}",
                      "wait": "click" if i < len(order) - 1 else None,
                      "marks": [mk for mk, _ in steps[n]]} for i, n in enumerate(order)]
        else:
            beats = [{"say": str(spec.get("title") or ""),
                      "marks": [mk for n in order for mk, _ in steps[n]]}]
        if scr is not None:
            self._roamies.pin_to(scr, 60.0 + 25.0 * len(beats))
        self._roamies.draw({"beats": beats})
        return True

    def _set_buddy(self, on: bool) -> None:
        """Show or hide the Roamie buddy that follows the cursor (gui/roamie.py)."""
        if on and self._start_roamies():
            self._roamies.summon(show=True)
            return
        try:
            if on and self._buddy is None:
                from gui.roamie import RoamieBuddy
                self._buddy = RoamieBuddy()
                self._buddy.asked.connect(self._buddy_asked)
                self._buddy.area_requested.connect(self._pick_region)
            if self._buddy is None:
                return
            if on:
                self._buddy.start()
            else:
                self._buddy.stop()
            from memory.config_manager import save_plugin_config
            save_plugin_config("roamie", {"on": bool(on)})
            self._sync_dock()
        except Exception as e:
            print(f"[Roamie] {e}")

    # ── screen annotations (gui/annotate.py) ─────────────────────────────────
    def _on_annot(self, spec) -> None:
        try:
            spec = dict(spec or {})
            if spec.get("clear"):
                if self._annot is not None:
                    self._annot.clear()
                if self._roamies_on():
                    self._roamies.clear()
                return
            if "step" in spec and len(spec) == 1:
                if self._annot is not None:
                    self._annot.step(int(spec["step"]))
                return
            # Roamies draws them when it is running; the Qt overlay otherwise.
            if self._roamies_draw_annotations(spec):
                return
            if self._annot is None:
                from gui.annotate import AnnotationOverlay
                self._annot = AnnotationOverlay()
            self._annot.show_spec(spec)
        except Exception as e:
            self._log.append_log(f"ERR: annotations — {e}")

    def _pick_region(self) -> None:
        try:
            if self._picker is None:
                from gui.annotate import RegionPicker
                self._picker = RegionPicker()
                self._picker.picked.connect(self._region_picked)
            if self._annot is not None:
                self._annot.clear()
            self._picker.start()
        except Exception as e:
            self._log.append_log(f"ERR: region picker — {e}")

    def _region_picked(self, rect, _mon) -> None:
        from PyQt6.QtWidgets import QInputDialog
        q, ok = QInputDialog.getText(self, "Explain this",
                                     "What do you want to know? (leave empty to explain it)")
        if not ok:
            return
        params = {"mode": "area" if rect else "explain", "question": q.strip()}
        if rect:
            params["region"] = list(rect)
        if q.strip() and any(w in q.lower() for w in ("how do i", "how to", "how can i", "steps")):
            params["mode"] = "walkthrough"
        self._run_tool_async("annotate_screen", params, speak=False)

    def _buddy_asked(self, text: str) -> None:
        if self._buddy is not None:
            self._buddy.say("…")
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(text,), daemon=True).start()

    def _on_caption(self, kind: str, text: str) -> None:
        if not self._roamies_on():
            return
        if kind == "begin":
            self._captioned = True            # this reply is shown word by word, not again at the end
        elif kind == "cancel":
            self._captioned = False
        else:
            self._roamies.caption(kind, text)

    def _buddy_from_log(self, text: str) -> None:
        """Put the assistant's own lines in the buddy's bubble."""
        if self._roamies_on():
            name = (self._assistant_name or "").strip()
            t = str(text or "")
            if t.startswith("You:"):
                self._roamies.heard(t[4:].strip())
            elif name and t.startswith(name + ":"):
                if self._captioned:
                    self._captioned = False
                    return
                self._roamies.say_reply(t[len(name) + 1:].strip())
            return
        b = self._buddy
        if b is None or not b.isVisible():
            return
        name = (self._assistant_name or "").strip()
        t = str(text or "")
        for tag in (f"{name}:", "PILOT:"):
            if tag and t.startswith(tag):
                b.say(t[len(tag):].strip())
                return

    def _sync_dock(self) -> None:
        try:
            from memory.config_manager import get_hud_style, get_plugin_config
            ultron = bool(get_plugin_config("ultron_takeover").get("active"))
            sharing = bool(getattr(self, "_sharing", False))
            style = get_hud_style()
            # Keep the look and the identity in step. If the app was closed in
            # the middle of a switch, the saved look can be Ultron's while
            # JARVIS is in charge (or the other way round): repair it here
            # instead of showing one assistant in the other's body.
            from memory.config_manager import ULTRON_STYLES, JARVIS_STYLES, PERSONA_STYLES
            persona = "" if ultron else str(get_plugin_config("persona").get("active") or "")
            if getattr(self, "_fx", None) is not None:
                pass        # a takeover scene is playing; it sets the look itself
            elif persona:
                if style != persona:
                    style = persona
                    self._set_hud_style(style)
            elif not ultron and style in ULTRON_STYLES + PERSONA_STYLES:
                orig = (get_plugin_config("ultron_takeover").get("orig") or {})
                style = orig.get("hud") if orig.get("hud") in JARVIS_STYLES else "deck"
                self._set_hud_style(style)
            elif ultron and style not in ULTRON_STYLES:
                view = get_plugin_config("ultron_takeover").get("view")
                style = view if view in ULTRON_STYLES else "ublob"
                self._set_hud_style(style)
        except Exception:
            return
        if getattr(self, "_buddy", None) is not None:
            self._buddy.ultron = ultron
        if getattr(self, "_roamies", None) is not None:
            want = self._roamie_look()
            self._roamies.set_tint(self._roamie_tint())
            if self._roamies.look != want:
                self._roamies.set_look(want)
        self._set_ultron_shell(ultron, style)
        if hasattr(self, "_ultron_btn"):
            me = self._current_ai()
            self._ultron_btn._label = {k: n.upper() for k, n, _, _ in self.ASSISTANTS}[me]
            self._ultron_btn._kind = "ultron" if me == "ultron" else "mark" if me == "jarvis" else "chip"
            self._ultron_btn.update()
            self._view_btn.setVisible(ultron)          # blob/face is only Ultron's
            self._dock_share_btn.setChecked(sharing)
            face = style == "uface"
            self._view_btn._kind = "ultron" if face else "blob"
            self._view_btn._label = "FACE" if face else "BLOB"
            self._view_btn.update()

    def _ask_pilot(self) -> None:
        from PyQt6.QtWidgets import QInputDialog
        goal, ok = QInputDialog.getText(self, "Pilot mode",
                                        "What should I do on your PC?\n"
                                        "(Esc twice or move the mouse to stop me.)")
        if ok and goal.strip():
            self._run_tool_async("pilot", {"goal": goal.strip()}, speak=True)

    def _open_command_center(self, section: str = "") -> None:
        """The Command Center window: everything he is doing, in one place."""
        try:
            if self._cc is None:
                from gui.command_center import CommandCenter
                self._cc = CommandCenter(
                    run_tool=lambda n, p, speak=False: self._run_tool_async(n, p, speak=speak),
                    say=self.say_cb,
                    actions={"roamie": self._f8_buddy, "omniroute": self._open_omniroute,
                             "settings": lambda: (self._drawer_btn.setChecked(True), self._toggle_drawer(True))})
            if section:
                self._cc.show_section(section)
            self._cc.show()
            self._cc.raise_()
            self._cc.activateWindow()
            self._cc.refresh()
        except Exception as e:
            self._log.append_log(f"ERR: Command Center — {e}")

    def _open_full_access(self) -> None:
        from gui.full_access_dialog import FullAccessDialog
        old = getattr(self, "_access_dialog", None)
        if old is None or not old.isVisible():
            self._access_dialog = FullAccessDialog(self)
        self._access_dialog.show()
        self._access_dialog.raise_()

    def _open_update(self) -> None:
        from gui.update_dialog import UpdateDialog
        dialog = getattr(self, "_update_dialog", None)
        if dialog is None or not (dialog.isVisible() or dialog.fetch.busy):
            dialog = self._update_dialog = UpdateDialog(self)
        dialog.show()                                # not modal: Jarvis stays usable
        dialog.raise_()

    def _open_holo(self, mode: str = "") -> None:
        try:
            if mode == "close":
                if self._holo is not None:
                    self._holo.close()
                return
            if self._holo is None:
                from gui.holo_lab import HoloLab
                self._holo = HoloLab(self)
            verb, _, arg = mode.partition(":")
            if verb == "create":
                self._holo.set_mode("creator")
                self._holo.experience("Creator").design(arg)
            elif verb == "realm":
                self._holo.set_mode("arcana")
                self._holo.experience("Arcana").design(arg)
            elif verb == "world":
                self._holo.set_mode("god mode")
                self._holo.experience("God mode").command(arg)
            elif verb == "saved":
                self._holo.set_mode("creator")
                if not self._holo.experience("Creator").open_saved(arg):
                    self._log.append_log(f"ERR: Holo Lab — no saved hologram called '{arg}'")
            elif verb == "save":
                self._holo.experience("Creator").save()
            elif verb == "calibrate":
                self._holo.calibrate()
            elif verb == "glow":
                self._holo.bloom.on, self._holo.bloom.slow = arg == "on", 0
            elif verb == "gestures":
                self._holo.gestures_on = arg == "on"
            elif verb == "gesture":
                g, _, does = arg.partition("=")
                if not self._holo.map_gesture(g, does):
                    self._log.append_log(f"ERR: Holo Lab — unknown gesture or action: {arg}")
            elif mode:
                self._holo.set_mode(mode)
            self._holo.show()
            self._holo.raise_()
            self._holo.activateWindow()
        except Exception as e:
            self._log.append_log(f"ERR: Holo Lab — {e}")

    def _open_game_pilot(self) -> None:
        try:
            if getattr(self, "_game_dlg", None) is None:
                from gui.game_panel import GamePanel
                self._game_dlg = GamePanel(self, run_tool=lambda p: self._run_tool_async("game_pilot", p, speak=False))
            self._game_dlg.reopen()
        except Exception as e:
            self._log.append_log(f"ERR: Game Pilot — {e}")

    def _ask_navigator(self) -> None:
        from PyQt6.QtWidgets import QInputDialog
        goal, ok = QInputDialog.getText(self, "Navigator",
                                        "What should I get done on your PC?\n"
                                        "(I plan it and work through it. Esc twice stops me;\n"
                                        "moving the mouse pauses me.)")
        if ok and goal.strip():
            self._run_tool_async("navigator", {"goal": goal.strip()}, speak=True)

    def _ask_camera_model(self) -> None:
        from PyQt6.QtWidgets import QInputDialog
        what, ok = QInputDialog.getText(self, "3-D model from the camera",
                                        "Hold the object up to the camera.\n"
                                        "Anything I should know? (optional)")
        if ok:
            self._run_tool_async("camera_model", {"request": what.strip()}, speak=True)

    ASSISTANTS = (("jarvis", "JARVIS", "#00d4ff", "calm butler"),
                  ("ultron", "Ultron", "#ff2a2a", "cold genius"),
                  ("friday", "Friday", "#ff9d2e", "tactical and cheeky"),
                  ("nova", "EV", "#e45cff", "curious lab partner"))

    def _current_ai(self) -> str:
        from plugins.persona import who
        return who()

    def _ai_menu(self):
        from PyQt6.QtGui import QIcon, QPixmap
        from PyQt6.QtWidgets import QMenu
        menu = QMenu(self)
        menu.setStyleSheet("QMenu{background:#0d121c;color:#eef3ff;border:1px solid #26324a;border-radius:12px;"
                           "padding:6px;} QMenu::item{padding:9px 22px 9px 14px;border-radius:8px;} "
                           "QMenu::item:selected{background:#1c2740;}")
        me = self._current_ai()
        for key, name, colour, about in self.ASSISTANTS:
            dot = QPixmap(14, 14)
            dot.fill(QColor(0, 0, 0, 0))
            p = QPainter(dot)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(colour))
            p.drawEllipse(1, 1, 12, 12)
            p.end()
            act = menu.addAction(QIcon(dot), f"{name}  ·  {about}" + ("   ✓" if key == me else ""))
            act.setData(key)
            act.triggered.connect(lambda _=False, k=key: self._choose_ai(k))
        return menu

    def _open_ai_menu(self) -> None:
        from PyQt6.QtCore import QPoint
        menu = self._ai_menu()
        size = menu.sizeHint()
        menu.exec(self._ultron_btn.mapToGlobal(QPoint((self._ultron_btn.width() - size.width()) // 2,
                                                      -size.height() - 6)))

    def _choose_ai(self, key: str) -> None:
        if key == self._current_ai():
            return
        if key == "ultron":
            self._run_tool_async("ultron_takeover", {"action": "takeover", "now": True}, speak=False)
        else:
            self._run_tool_async("persona", {"action": key}, speak=False)

    def _toggle_ultron_view(self) -> None:
        from memory.config_manager import get_hud_style, save_plugin_config
        want = "ublob" if get_hud_style() == "uface" else (
            "uface" if get_hud_style() == "ublob" else "ublob")
        try:
            save_plugin_config("ultron_takeover", {"view": want})
        except Exception:
            pass
        self._set_hud_style(want)
        self._log.append_log("SYS: Ultron — " + ("the face." if want == "uface" else "the blob."))

    def _open_omniroute(self) -> None:
        try:
            from gui.omniroute_panel import OmniRoutePanel
            if self._omni_panel is not None and self._omni_panel.isVisible():
                self._omni_panel.raise_()
                return
            self._omni_panel = OmniRoutePanel(self, log=self._log.append_log)
            self._omni_panel.show()
        except Exception as e:
            self._log.append_log(f"ERR: OmniRoute panel — {e}")

    def _set_accent(self, hx: str) -> None:
        self._preview_ui_color(hx)
        try:
            from memory.config_manager import update_config
            update_config(ui_color=hx.strip().lower())
        except Exception as e:
            self._log.append_log(f"ERR: Colour not saved — {e}")
        self._on_look_changed("accent")

    def _on_file_selected(self, path: str):
        self._current_file = path
        p    = Path(path)
        cat  = _file_category(p)
        icon, _ = _FILE_ICONS.get(cat, _FILE_ICONS["unknown"])
        if cat == "folder":
            n = self._drop_zone._folder_files
            self._file_hint.setText(
                f"{icon}  {p.name}  ·  {n} files  ·  Tell {self._assistant_name} "
                f"what to change in it")
            self._log.append_log(f"FOLDER: {p.name} ({n} files) loaded")
            if self.on_text_command:
                msg = (
                    f"[FOLDER_UPLOADED] path={path} | name={p.name} | files={n} | "
                    f"Briefly tell the user the project folder '{p.name}' is loaded "
                    f"and that you can improve, fix or extend it with the coding "
                    f"model — ask what they want changed. When they say, call "
                    f"dev_agent with mode='improve' and their request as the "
                    f"description."
                )
                threading.Thread(target=self.on_text_command, args=(msg,),
                                 daemon=True).start()
            return
        size = _fmt_size(p.stat().st_size)
        self._file_hint.setText(f"{icon}  {p.name}  ·  {size}  ·  Tell {self._assistant_name} what to do with it")
        self._log.append_log(f"FILE: {p.name} ({size}) loaded")
        if self.on_text_command:
            msg = (
                f"[FILE_UPLOADED] path={path} | name={p.name} | "
                f"type={p.suffix.lstrip('.')} | size={size} | "
                f"Briefly tell the user you can see the file '{p.name}' "
                f"({size}) has been uploaded and ask what they'd like to do with it."
            )
            threading.Thread(target=self.on_text_command, args=(msg,), daemon=True).start()

    def notify_phone_connected(self) -> None:
        if self._remote_overlay and self._remote_overlay.isVisible():
            self._remote_overlay.mark_connected()

    def _open_remote(self):
        if not self.on_remote_clicked:
            self._log.append_log("SYS: Dashboard not running — remote unavailable.")
            return
        result = self.on_remote_clicked()
        if not result:
            self._log.append_log("SYS: Could not generate remote key.")
            return
        url    = result[0]
        key    = result[1]
        auto   = result[2] if len(result) >= 3 else ""
        manual = result[3] if len(result) >= 4 else url
        berr   = result[4] if len(result) >= 5 else ""
        if self._remote_overlay:
            try:
                self._remote_overlay._do_close()
            except RuntimeError:
                pass
        cw  = self.centralWidget()
        ow, oh = RemoteKeyOverlay._OW, RemoteKeyOverlay._OH
        ov  = RemoteKeyOverlay(url, key, auto_login_url=auto, manual_url=manual,
                               expiry_secs=600, parent=cw,
                               bind_error=berr)
        ov.set_new_key_callback(self.on_remote_clicked)
        ov.closed.connect(lambda: setattr(self, '_remote_overlay', None))
        self._show_popup(ov, ow, oh)
        self._remote_overlay = ov
        self._log.append_log(f"SYS: Remote key generated — manual: {manual or url}")

    # ── Auto-start ──────────────────────────────────────────────────────────────

    def _check_autostart(self) -> bool:
        """Returns True if auto-start is currently registered on this OS."""
        try:
            if _OS == "Windows":
                import winreg
                key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_READ)
                try:
                    winreg.QueryValueEx(key, "JARVIS_AI")
                    return True
                except FileNotFoundError:
                    return False
                finally:
                    winreg.CloseKey(key)
            elif _OS == "Darwin":
                return (Path.home() / "Library" / "LaunchAgents"
                        / "com.jarvis.assistant.plist").exists()
            else:
                return (Path.home() / ".config" / "autostart" / "jarvis.desktop").exists()
        except Exception:
            return False

    def _toggle_autostart(self):
        currently_on = self._check_autostart()
        try:
            script = str(Path(__file__).resolve().parent.parent / "main.py")
            if _OS == "Windows":
                import winreg
                reg = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                    r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_ALL_ACCESS)
                if currently_on:
                    winreg.DeleteValue(reg, "JARVIS_AI")
                else:
                    pythonw = Path(sys.executable).parent / "pythonw.exe"
                    exe = str(pythonw if pythonw.exists() else sys.executable)
                    winreg.SetValueEx(reg, "JARVIS_AI", 0, winreg.REG_SZ,
                                      f'"{exe}" "{script}"')
                winreg.CloseKey(reg)
            elif _OS == "Darwin":
                plist_dir = Path.home() / "Library" / "LaunchAgents"
                plist_dir.mkdir(parents=True, exist_ok=True)
                plist = plist_dir / "com.jarvis.assistant.plist"
                if currently_on:
                    plist.unlink(missing_ok=True)
                else:
                    plist.write_text(
                        '<?xml version="1.0" encoding="UTF-8"?>\n'
                        '<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" '
                        '"http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n'
                        '<plist version="1.0"><dict>\n'
                        '  <key>Label</key><string>com.jarvis.assistant</string>\n'
                        '  <key>ProgramArguments</key><array>\n'
                        f'    <string>{sys.executable}</string>\n'
                        f'    <string>{script}</string>\n'
                        '  </array>\n'
                        '  <key>RunAtLoad</key><true/>\n'
                        '</dict></plist>\n'
                    )
            else:
                desk_dir = Path.home() / ".config" / "autostart"
                desk_dir.mkdir(parents=True, exist_ok=True)
                desk = desk_dir / "jarvis.desktop"
                if currently_on:
                    desk.unlink(missing_ok=True)
                else:
                    desk.write_text(
                        "[Desktop Entry]\n"
                        f"Name={self._assistant_name}\n"
                        f"Exec={sys.executable} {script}\n"
                        "Type=Application\nTerminal=false\n"
                        "X-GNOME-Autostart-enabled=true\n"
                    )
            enabled = not currently_on
            self._update_autostart_btn(enabled)
            self._log.append_log(
                f"SYS: Auto-start {'enabled' if enabled else 'disabled'}.")
        except Exception as e:
            self._log.append_log(f"ERR: Auto-start failed — {e}")

    def _update_autostart_btn(self, enabled: bool):
        if not hasattr(self, '_autostart_btn'):
            return
        self._autostart_btn.setText("◉  AUTO-START: ON" if enabled else "◉  AUTO-START: OFF")
        self._autostart_btn.setStyleSheet(btn_css("on" if enabled else "off"))

    def _set_unlock_pin(self):
        """The PIN that opens the lock screen another way (core/inputlock) -
        when Face Lock does not recognise the owner. Only its hash is kept."""
        from PyQt6.QtWidgets import QInputDialog, QLineEdit, QMessageBox
        from core import inputlock
        pw = QLineEdit.EchoMode.Password
        current = ""
        if inputlock.has_pin():
            current, ok = QInputDialog.getText(self, "Unlock PIN", "Your current PIN:", pw)
            if not ok:
                return
        pin, ok = QInputDialog.getText(
            self, "Unlock PIN",
            "A new PIN (at least 4 characters). It opens the lock screen when Face Lock "
            "does not recognise you:", pw)
        if not ok:
            return
        problem = inputlock.pin_problem(pin)
        if problem:
            QMessageBox.warning(self, "Unlock PIN", f"That PIN cannot be used: {problem}.")
            return
        again, ok = QInputDialog.getText(self, "Unlock PIN", "The same PIN again:", pw)
        if not ok:
            return
        if again.strip() != pin.strip():
            QMessageBox.warning(self, "Unlock PIN", "The two PINs are not the same. Nothing was changed.")
            return
        if inputlock.set_pin(pin, current):
            QMessageBox.information(self, "Unlock PIN", "Saved.")
        else:
            QMessageBox.warning(self, "Unlock PIN", "That is not your current PIN. Nothing was changed.")

    def _toggle_brief(self):
        from memory.config_manager import get_brief_enabled, save_brief_enabled
        new_val = not get_brief_enabled()
        save_brief_enabled(new_val)
        self._update_brief_btn(new_val)
        # The briefing is a routine now (core/routines); the switch drives it.
        try:
            from core.routines import desktop as _routines
            _routines.set_builtin_enabled("briefing", new_val)
        except Exception as e:
            print(f"[Routines] briefing switch not mirrored: {e}")

    # ── Wake word settings ───────────────────────────────────────────────────

    def _wake_state(self) -> dict:
        """Combined state for the two wake-word buttons. Readiness is a cheap,
        deterministic on-disk check now (see core.wake_word.is_ready), so there
        is nothing to cache — the button never flickers to a stale value."""
        if self.wake_get_state:
            try:
                s = self.wake_get_state()
                return {"ready": bool(s.get("ready")),
                        "enabled": bool(s.get("enabled")),
                        "awake": bool(s.get("awake"))}
            except Exception:
                pass
        # Before JarvisLive has wired its callback (drawer built at startup).
        ready, enabled = False, False
        try:
            from core.wake_word import is_ready
            from memory.config_manager import get_wake_word_enabled
            ready, enabled = is_ready(), get_wake_word_enabled()
        except Exception:
            pass
        return {"ready": ready, "enabled": enabled, "awake": True}

    def _refresh_wake_btns(self):
        if not hasattr(self, '_wake_btn'):
            return
        st = self._wake_state()
        _on, _off = btn_css("on"), btn_css("off")
        self._wake_btn.setEnabled(True)
        if not st["ready"]:
            self._wake_btn.setText("⬇  WAKE WORD: DOWNLOAD")
            self._wake_btn.setStyleSheet(_off)
            self._wake_sleep_btn.hide()
        elif st["enabled"]:
            self._wake_btn.setText("🎙  WAKE WORD: ON")
            self._wake_btn.setStyleSheet(_on)
            self._wake_sleep_btn.show()
            self._wake_sleep_btn.setText("😴  SLEEP NOW" if st["awake"] else "👂  WAKE NOW")
            self._wake_sleep_btn.setStyleSheet(_off)
        else:
            self._wake_btn.setText("🎙  WAKE WORD: OFF")
            self._wake_btn.setStyleSheet(_off)
            self._wake_sleep_btn.hide()

    def _refresh_talk_btns(self):
        """Repaint the push-to-talk row from the saved setting."""
        if not hasattr(self, "_ptt_btn"):
            return
        from core.hotkey import chord_label
        from memory.config_manager import get_push_to_talk_enabled

        ptt = get_push_to_talk_enabled()
        self._ptt_btn.setText(f"🎚  PUSH-TO-TALK: {chord_label()}" if ptt
                              else "🎚  PUSH-TO-TALK: OFF")
        self._ptt_btn.setStyleSheet(btn_css("on" if ptt else "off"))
        self._ptt_btn.setToolTip(
            "Microphone stays closed until you hold the key — nothing is sent "
            "while you are not holding it." if ptt
            else "Hold a key to talk instead of streaming the mic continuously.")

    def _refresh_hud_btn(self):
        from memory.config_manager import get_hud_style
        style = get_hud_style()
        # None of them is "off", so all read as active — this is a choice
        # between looks, not a switch with a disabled side. Each tap moves on.
        self._hud_btn.setText({"face": "🧑  HUD: ANIMATED FACE", "core": "◉  HUD: REACTOR CORE",
                               "ublob": "⬤  HUD: ULTRON BLOB", "uface": "☗  HUD: ULTRON FACE"}
                              .get(style, "◎  HUD: DECK CORE"))
        self._hud_btn.setStyleSheet(btn_css("choice"))
        self._hud_btn.setToolTip({
            "face": "An animated head that speaks your words and shows what JARVIS is "
                    "doing. Tap to switch to the reactor core.",
            "core": "A 3-D reactor core that turns with the state and moves with your "
                    "voice. Tap to switch to the deck core.",
        }.get(style, "Rings around the voice: cyan while listening, amber while speaking. "
                     "Tap to switch to the animated head."))

    def _toggle_hud_style(self):
        """Swap the centrepiece. Both objects stay in memory, so the change is
        instant and switching back costs nothing."""
        from memory.config_manager import JARVIS_STYLES as HUD_STYLES, get_hud_style, save_hud_style
        now = get_hud_style()
        want = HUD_STYLES[(HUD_STYLES.index(now) + 1) % len(HUD_STYLES)] if now in HUD_STYLES else "deck"
        save_hud_style(want)
        try:
            self.hud.hud_style = want
            self.hud.update()
        except Exception:
            pass
        self._refresh_hud_btn()
        self._log.append_log({"face": "SYS: HUD switched to the animated face.",
                              "core": "SYS: HUD switched to the reactor core."}.get(
                                  want, "SYS: HUD switched to the deck core."))

    def _toggle_ptt(self):
        from memory.config_manager import (get_push_to_talk_enabled,
                                           save_push_to_talk_enabled)
        want = not get_push_to_talk_enabled()
        save_push_to_talk_enabled(want)
        scope = None
        if self.on_push_to_talk:
            try:
                scope = self.on_push_to_talk(want)
            except Exception as e:
                self._log.append_log(f"ERR: Push-to-talk failed — {e}")
                save_push_to_talk_enabled(False)
                want = False
        self._apply_ptt_shortcut(want and scope != "global")
        self._refresh_talk_btns()

    def _apply_ptt_shortcut(self, needed: bool):
        """Bind the chord inside the window when no global hook is available.

        On macOS and Linux there is no dependency-free way to read global key
        state, so the chord is at least live whenever this window has focus.
        Qt gives no key-release for a QShortcut, so a press latches the mic open
        and a short timer closes it; held down, auto-repeat keeps pushing that
        timer out, which behaves like holding a key.
        """
        from PyQt6.QtGui import QKeySequence, QShortcut
        from core.hotkey import qt_sequence

        if not needed:
            sc = getattr(self, "_ptt_sc", None)
            if sc is not None:
                sc.setEnabled(False)
                self._ptt_sc = None
            self._ptt_hold(False)
            return
        if getattr(self, "_ptt_sc", None) is not None:
            return

        self._ptt_release = QTimer(self)
        self._ptt_release.setSingleShot(True)
        self._ptt_release.setInterval(420)
        self._ptt_release.timeout.connect(lambda: self._ptt_hold(False))

        def _press():
            self._ptt_hold(True)
            self._ptt_release.start()

        self._ptt_sc = QShortcut(QKeySequence(qt_sequence()), self)
        self._ptt_sc.setAutoRepeat(True)
        self._ptt_sc.activated.connect(_press)

    def _ptt_hold(self, held: bool):
        """Report a windowed press/release to whoever owns the microphone."""
        cb = getattr(self, "ptt_hold", None)
        if cb:
            try:
                cb(bool(held))
            except Exception:
                pass

    def _toggle_wake_word(self):
        st = self._wake_state()
        if not st["ready"]:
            # First time: download openwakeword + model in a worker thread.
            self._wake_btn.setText("⬇  DOWNLOADING… (one-time)")
            self._wake_btn.setEnabled(False)
            def _work():
                try:
                    from core.wake_word import install_and_download
                    ok, msg = install_and_download(
                        logger=lambda m: self._log_sig.emit(f"SYS: {m}"))
                except Exception as e:
                    ok, msg = False, str(e)
                if ok and self.on_wake_toggle:
                    try:
                        self.on_wake_toggle(True)   # auto-enable after a successful download
                    except Exception:
                        pass
                self._wake_dl_sig.emit(ok, msg)
            threading.Thread(target=_work, daemon=True).start()
            return
        # Already downloaded → just flip enabled/disabled through JarvisLive.
        if self.on_wake_toggle:
            try:
                self.on_wake_toggle(not st["enabled"])
            except Exception:
                pass
        self._refresh_wake_btns()

    def _on_wake_install_done(self, ok: bool, msg: str):
        self._log_sig.emit(f"SYS: {'Wake word ready.' if ok else 'Wake word setup failed: ' + msg}")
        self._refresh_wake_btns()

    def _tap_wake_manual(self):
        if self.on_wake_manual:
            try:
                self.on_wake_manual()
            except Exception:
                pass
        self._refresh_wake_btns()

    def _update_brief_btn(self, enabled: bool):
        if not hasattr(self, '_brief_btn'):
            return
        self._brief_btn.setText("☀  MORNING BRIEF: ON" if enabled else "☀  MORNING BRIEF: OFF")
        self._brief_btn.setStyleSheet(btn_css("on" if enabled else "off"))

    def _open_customize(self):
        cfg = _read_full_config()
        if self._customize_overlay:
            try:
                self._customize_overlay.hide()
            except RuntimeError:
                pass
        cw = self.centralWidget()
        ov = CustomizeOverlay(
            cfg.get("assistant_name", "JARVIS") or "JARVIS",
            cfg.get("user_name", ""),
            cfg.get("ui_color", "") or DEFAULT_UI_COLOR,
            cfg.get("voice_name", ""),
            parent=cw,
        )
        ov.on_preview = self._preview_ui_color
        ov.saved.connect(self._apply_name_update)
        self._show_popup(ov, CustomizeOverlay._OW, CustomizeOverlay._OH)
        self._customize_overlay = ov

    def _preview_ui_color(self, hex_color: str):
        """Live preview — paints the whole interface the new colour (does NOT write to config)."""
        old = current_palette()
        if apply_ui_accent(hex_color):
            retheme_all_widgets(old, current_palette())

    def _apply_name_update(self, name: str, user_name: str, ui_color: str = "",
                           voice: str = ""):
        """Update all name/theme-dependent UI elements and persist to config."""
        self._assistant_name = name.strip() or "JARVIS"
        display = self._assistant_name.upper()
        self.setWindowTitle(f"{display} — {APP_VERSION}")
        self._title_lbl.setText(display)
        self._title_lbl.setToolTip(self._subtitle(display))
        self._log._ai_name_lc = self._assistant_name.lower()
        self.hud._assistant_name = display

        color_changed = False
        if ui_color:
            old = current_palette()
            if apply_ui_accent(ui_color):
                # Live-paint the whole interface (panels, buttons, borders, HUD)
                retheme_all_widgets(old, current_palette())
                color_changed = old["PRI"] != C.PRI

        # Voice change → persist and, if it actually changed, rebuild the Live
        # session so the new voice takes effect (it's fixed at connect time).
        voice_changed = False
        if voice:
            from memory.config_manager import get_voice, save_voice
            if voice != get_voice():
                save_voice(voice)
                voice_changed = True

        try:
            from memory.config_manager import update_config
            fields = {"assistant_name": self._assistant_name, "user_name": user_name.strip()}
            if ui_color:
                fields["ui_color"] = ui_color.strip().lower()
            update_config(**fields)
            self._log.append_log(f"SYS: Identity updated — {display}")
            if color_changed:
                self._log.append_log(f"SYS: UI colour applied — {ui_color}")
            if voice_changed:
                self._log.append_log(f"SYS: Voice set — {voice}")
        except Exception as e:
            self._log.append_log(f"ERR: Config save failed — {e}")

        self._refresh_identity_rows()

        if voice_changed and self.on_voice_change:
            self.on_voice_change()

    def _centre_overlay(self, ov) -> None:
        """Place a floating overlay in the middle of the HUD and show it."""
        self._show_popup(ov)

    # ── Pop-ups: one at a time, always inside the window ─────────────────────
    _POPUP_TYPES = ("SetupOverlay", "CustomizeOverlay", "PluginManagerOverlay",
                    "AudioDeviceOverlay", "MemoryOverlay", "PluginSettingsOverlay",
                    "RemoteKeyOverlay", "ProvidersOverlay", "AppearanceOverlay")

    def _popups(self) -> list:
        cw = self.centralWidget()
        if cw is None:
            return []
        return [w for w in cw.children()
                if isinstance(w, QWidget) and type(w).__name__ in self._POPUP_TYPES]

    def _close_popups(self, keep=None) -> None:
        """Close every open pop-up except `keep` (and first-run setup, which
        stays until it is done)."""
        for w in self._popups():
            if w is keep or not w.isVisible() or type(w).__name__ == "SetupOverlay":
                continue
            try:
                if hasattr(w, "_do_close"):
                    w._do_close()
                else:
                    w.hide()
            except RuntimeError:
                pass

    def _show_popup(self, ov, w: int | None = None, h: int | None = None) -> None:
        """Show a pop-up: the others close, the drawers close, and it is
        fitted between the header and the dock - now and on every resize."""
        self._close_popups(keep=ov)
        self._close_setup()
        self._close_controls()
        if w is None or h is None:
            ov.adjustSize()
            hint = ov.sizeHint()
            w = w or max(ov.width(), hint.width())
            h = h or max(ov.height(), hint.height())
        ov._want = (int(w), int(h))
        self._fit_popup(ov)
        ov.show()
        ov.raise_()

    def _fit_popup(self, ov) -> None:
        cw = self.centralWidget()
        want_w, want_h = getattr(ov, "_want", (ov.width(), ov.height()))
        top = (self._header.height() + 6) if hasattr(self, "_header") else 8
        bottom = cw.height() - ((self._dock.height() + 4) if hasattr(self, "_dock") else 8)
        if bottom - top < 320:                       # tiny window: use all of it
            top, bottom = 6, cw.height() - 6
        avail_w = max(200, cw.width() - 24)
        if ov.minimumWidth() == ov.maximumWidth() and ov.minimumWidth() > avail_w:
            ov.setFixedWidth(avail_w)
        w = min(want_w, avail_w)
        if ov.minimumWidth() == ov.maximumWidth():
            w = ov.minimumWidth()
        h = max(120, min(want_h, bottom - top))
        ov.setGeometry((cw.width() - w) // 2, top + max(0, (bottom - top - h) // 2), w, h)

    # ── Audio devices ────────────────────────────────────────────────────────

    def _open_audio_devices(self):
        ov = AudioDeviceOverlay(parent=self.centralWidget())
        ov.picked.connect(self._on_audio_devices_applied)
        self._centre_overlay(ov)
        self._audio_overlay = ov            # keep a reference so it isn't GC'd

    def _on_audio_devices_applied(self):
        self._log.append_log("SYS: Audio devices updated.")
        if self.on_audio_device_change:
            self.on_audio_device_change()

    # ── Engine & providers ───────────────────────────────────────────────────

    def _open_providers(self):
        """Open the engine panel. Everything it needs is imported on this call.

        A failure here must not take the drawer with it — the folder can be
        deleted, which is the point of it being a folder, and the honest answer
        to that is a line in the log rather than a traceback.
        """
        try:
            ov = ProvidersOverlay(parent=self.centralWidget())
        except ImportError:
            self._log.append_log(
                "SYS: The providers folder is not installed — "
                "the assistant runs on Gemini Live.")
            return
        except Exception as e:
            self._log.append_log(f"SYS: Provider settings unavailable: {e}")
            return
        ov.changed.connect(self._on_providers_applied)
        self._centre_overlay(ov)
        self._providers_overlay = ov        # keep a reference so it isn't GC'd

    def _on_providers_applied(self):
        """Rebuild the session so the new engine takes over.

        Reuses the audio-device callback rather than adding a second one: both
        mean 'the conversation has to be rebuilt', main.py already keeps the
        transcript across such a rebuild through session resumption, and one
        path that is known to work is better than two that look alike."""
        self._refresh_identity_rows()
        self._log.append_log("SYS: Engine settings saved — reconnecting.")
        if self.on_audio_device_change:
            self.on_audio_device_change()

    # ── Memory panel ─────────────────────────────────────────────────────────

    def _open_memory_panel(self):
        ov = MemoryOverlay(parent=self.centralWidget())
        self._centre_overlay(ov)
        self._memory_overlay = ov

    # ── Irreversible-action confirmation ─────────────────────────────────────

    def _show_confirm_banner(self, title: str, detail: str):
        self._hide_confirm_banner()
        ov = ConfirmBanner(title, detail, parent=self.centralWidget())
        ov.answered.connect(self._on_confirm_answered)
        self._centre_overlay(ov)
        self._confirm_overlay = ov

    def _hide_confirm_banner(self):
        ov = getattr(self, "_confirm_overlay", None)
        if ov is not None:
            ov.hide()
            ov.deleteLater()
            self._confirm_overlay = None

    def _on_confirm_answered(self, accepted: bool):
        # Tear the banner down first: core.confirm.resolve() may be about to
        # shut the machine down, and a live widget mid-callback is not where you
        # want to be when that happens.
        self._hide_confirm_banner()
        try:
            from core.confirm import resolve
            resolve(bool(accepted))
        except Exception as e:
            self._log.append_log(f"ERR: Confirmation failed — {e}")

    def _open_plugin_manager(self):
        plugins = self.get_plugins() if self.get_plugins else []
        cw = self.centralWidget()
        ov = PluginManagerOverlay(plugins, parent=cw)
        self._show_popup(ov, ov.sizeHint().width(), ov.sizeHint().height())
        self._plugin_manager_overlay = ov   # keep a reference so it isn't GC'd

    def _open_plugin_settings(self):
        sections = self.get_plugin_settings() if self.get_plugin_settings else []
        cw = self.centralWidget()
        ov = PluginSettingsOverlay(sections, parent=cw)
        self._show_popup(ov, PluginSettingsOverlay._OW, 560)
        self._plugin_settings_overlay = ov   # keep a reference so it isn't GC'd

    # ── Clipboard intelligence ───────────────────────────────────────────────────

    def _on_clipboard_changed(self):
        try:
            text = QApplication.clipboard().text().strip()
            if len(text) >= 10:
                self._clipboard_sig.emit(text)
        except Exception:
            pass

    def _show_clipboard_panel(self, text: str):
        self._clipboard_panel.show_clipboard(text)
        self._position_clipboard_panel()

    def _position_clipboard_panel(self):
        cw = self.centralWidget()
        pw = ClipboardPanel._W
        ph = self._clipboard_panel.sizeHint().height() or ClipboardPanel._H
        x = (cw.width() - pw) // 2
        y = cw.height() - ph - 6
        self._clipboard_panel.setGeometry(x, y, pw, ph)
        self._clipboard_panel.raise_()

    def _on_clipboard_action(self, cmd: str):
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(cmd,), daemon=True).start()

    # ────────────────────────────────────────────────────────────────────────────

    def _do_interrupt(self):
        if self.on_interrupt:
            self.on_interrupt()

    def _toggle_mute(self):
        # A deliberate press settles the question: whatever the video did, or is
        # about to do, the user has now said what they want.
        self._video_auto_muted = False
        self._set_muted(not self._muted)

    def _set_muted(self, muted: bool, note: str = ""):
        muted = bool(muted)
        if muted == self._muted:
            return
        self._muted = muted
        self.hud.muted = muted
        self._style_mute_btn()
        if muted:
            self._apply_state("MUTED")
            self._log.append_log("SYS: Microphone muted." + (f" {note}" if note else ""))
        else:
            self._apply_state("LISTENING")
            self._log.append_log("SYS: Microphone active." + (f" {note}" if note else ""))

    def _style_mute_btn(self):
        if self._muted:
            self._mute_btn.set_look("mic_off", "MIC MUTED", "MUTED_C")
        else:
            self._mute_btn.set_look("mic", "MIC ACTIVE", "GREEN")
        self._refresh_status_strip()

    def _send(self):
        txt = self._input.text().strip()
        if not txt: return
        self._input.clear()
        self._log.append_log(f"You: {txt}")
        if self.on_text_command:
            threading.Thread(target=self.on_text_command, args=(txt,), daemon=True).start()

    def _apply_state(self, state: str):
        self.hud.state    = state
        self.hud.speaking = (state == "SPEAKING")
        if hasattr(self, "_state_chip"):
            self._state_chip.set_state(state)

    def _check_config(self) -> bool:
        d = _read_full_config()
        if not d.get("os_system"):
            return False
        providers = d.get("providers") if isinstance(d.get("providers"), dict) else {}
        # A Gemini key, or a choice to run without one: a local engine needs no key.
        return bool(d.get("gemini_api_key") or d.get("local_only")
                    or str(providers.get("mode") or "").lower() == "pipeline")

    def _show_setup(self):
        ov = SetupOverlay(self.centralWidget())
        ov.done.connect(self._on_setup_done)
        self._show_popup(ov, 460, 440)
        self._overlay = ov

    def _on_setup_done(self, key: str, os_name: str):
        # Merged into the settings, never written over them. This used to replace
        # the whole file with these two keys, so re-entering a key after an
        # "API key invalid" error erased every other setting — the wake word, the
        # local engine, plugin credentials, the assistant's name.
        from memory.config_manager import update_config
        fields = {"os_system": os_name, "local_only": not key}
        if key:
            fields["gemini_api_key"] = key
        update_config(**fields)
        try:
            from core import gemini as _gemini
            _gemini.api_key(refresh=True)
        except Exception:
            pass
        if not key:
            QTimer.singleShot(400, self._open_providers)
        self._ready = True
        if self._overlay:
            self._overlay.hide()
            self._overlay = None
        self._apply_state("LISTENING")
        self._assistant_name = _read_full_config().get("assistant_name", "JARVIS") or "JARVIS"
        self._log.append_log(f"SYS: Initialised. OS={os_name.upper()}. {self._assistant_name} online.")


