"""
gui/holo_lab.py — the Holo Lab window: your camera, with things of light on it.

The camera is read and hands are found on a worker thread; the window only
paints. No camera (or none free)? The mouse works as a hand: hold the button to
pinch. Nothing from the camera is saved or sent anywhere.

Keys: 1 build · 2 strings · I next instrument · S save · C clear · F full screen · Esc close
"""
from __future__ import annotations

import math
import threading
import time

from PyQt6.QtCore import QLineF, QPointF, QRectF, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QImage, QPainter, QPen, QPolygonF
from PyQt6.QtWidgets import QWidget

from core import holo
from gui.theme import C

_BONES = ((0, 1, 2, 3, 4), (0, 5, 6, 7, 8), (5, 9, 10, 11, 12), (9, 13, 14, 15, 16), (13, 17, 18, 19, 20), (0, 17))


class CameraFeed:
    """Newest camera frame and the hands in it."""

    def __init__(self):
        self.frame = None                # RGB array
        self.found: list = []
        self.stamp = 0
        self.problem = "starting the camera…"
        self._stop = threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True, name="holo-camera")
        self.thread.start()

    def _open(self):
        import cv2
        from core import cameras
        index = cameras.chosen()
        index = 0 if index is None else index
        cap = cameras.open_fast(index, (1280, 720, 30))
        if cap is None:
            cap = cv2.VideoCapture(index, cameras.backend())
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
        return cap

    def _run(self) -> None:
        cap = None
        try:
            import cv2
            from core.handtrack import HandTracker
            tracker = HandTracker()
            cap = self._open()
            misses = 0
            while not self._stop.is_set():
                ok, bgr = cap.read()
                if not ok:
                    misses += 1
                    if misses > 40:
                        self.problem = "no picture from the camera (is another app using it?) — the mouse works as a hand"
                        self.frame, self.found = None, []
                    time.sleep(0.05)
                    continue
                misses = 0
                rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
                found = tracker.find(rgb)
                self.frame, self.found, self.problem = rgb, found, ""
                self.stamp += 1
        except Exception as e:
            self.problem = f"camera unavailable ({e}) — the mouse works as a hand"
        finally:
            if cap is not None:
                cap.release()

    def close(self) -> None:
        self._stop.set()
        self.thread.join(timeout=2.0)


class HoloLab(QWidget):
    def __init__(self, parent=None, feed=None, sound: bool = True):
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("Holo Lab")
        self.resize(1100, 640)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.mode = "build"
        self.feed = feed
        self._own_feed = feed is None
        self._sound = sound
        self.reader = holo.HandReader()
        self.builder = holo.Builder()
        self.synth = None
        self.strings = holo.Strings()
        self.hands: list[holo.Hand] = []
        self._seen = 0
        self._mouse = None               # (x, y, pressed)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)

    # ── lifetime: the camera and speaker are only held while the window is open ──
    def showEvent(self, e):
        if self.feed is None:
            self.feed = CameraFeed()
        if self._sound and self.synth is None:
            self.synth = holo.Synth()
            self.strings.synth = self.synth
        self.timer.start(33)
        super().showEvent(e)

    def closeEvent(self, e):
        self.timer.stop()
        if self._own_feed and self.feed is not None:
            self.feed.close()
            self.feed = None
        if self.synth is not None:
            self.synth.close()
            self.synth = self.strings.synth = None
        super().closeEvent(e)

    def set_mode(self, mode: str) -> None:
        self.mode = "strings" if str(mode).lower().startswith(("s", "m")) else "build"
        self.builder.grabs.clear()
        self.strings.last.clear()
        self.update()

    # ── one frame ──
    def tick(self) -> None:
        feed = self.feed
        if feed is not None and feed.frame is not None:
            if feed.stamp != self._seen:
                self._seen = feed.stamp
                h, w = feed.frame.shape[:2]
                self.hands = self.reader.read(feed.found, w, h)
        else:
            self.hands = []
        hands = list(self.hands)
        if self._mouse and (self._mouse[2] or not hands):
            x, y, down = self._mouse
            hands.append(holo.Hand("mouse", down, x, y, 0.0, [(x, y)]))
        aspect = self.width() / max(1, self.height())
        if self.mode == "build":
            self.builder.update(hands, aspect)
        else:
            self.strings.update(hands)
        self.strings.shake = [s * 0.9 for s in self.strings.shake]
        self.update()

    def _at(self, e, down):
        p = e.position()
        self._mouse = (p.x() / max(1, self.width()), p.y() / max(1, self.height()), down)

    def mousePressEvent(self, e):
        self._at(e, True)
        self.tick()

    def mouseMoveEvent(self, e):
        self._at(e, bool(e.buttons() & Qt.MouseButton.LeftButton))

    def mouseReleaseEvent(self, e):
        self._at(e, False)
        self.tick()

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key.Key_Escape:
            self.close()
        elif k == Qt.Key.Key_1:
            self.set_mode("build")
        elif k == Qt.Key.Key_2:
            self.set_mode("strings")
        elif k == Qt.Key.Key_I:
            self.strings.instrument = (self.strings.instrument + 1) % len(holo.INSTRUMENTS)
        elif k == Qt.Key.Key_S:
            self.builder.message = self.builder.save()
        elif k == Qt.Key.Key_C:
            self.builder.clear()
        elif k == Qt.Key.Key_F:
            self.showNormal() if self.isFullScreen() else self.showFullScreen()
        else:
            super().keyPressEvent(e)

    # ── painting ──
    def _glow(self, p, lines, colour, width=1.6):
        for extra, alpha in ((6.0, 40), (3.0, 80), (0.0, 255)):
            c = QColor(colour)
            c.setAlpha(alpha)
            pen = QPen(c, width + extra)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLines(lines)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        W, H = self.width(), self.height()
        main, hot = QColor(C.PRI), QColor("#ffd166")
        p.fillRect(self.rect(), QColor("#03060a"))
        feed = self.feed
        if feed is not None and feed.frame is not None:
            rgb = feed.frame
            fh, fw = rgb.shape[:2]
            img = QImage(rgb.data, fw, fh, fw * 3, QImage.Format.Format_RGB888).mirrored(True, False)
            p.drawImage(QRectF(0, 0, W, H), img)         # stretched, so hands line up with the picture
            p.fillRect(self.rect(), QColor(2, 6, 12, 150))
        grid = QColor(main)
        grid.setAlpha(28)
        p.setPen(QPen(grid, 1))
        for i in range(1, 16):
            p.drawLine(QLineF(W * i / 16, 0, W * i / 16, H))
        for j in range(1, 9):
            p.drawLine(QLineF(0, H * j / 9, W, H * j / 9))
        if self.mode == "build":
            self._paint_build(p, W, H, main, hot)
        else:
            self._paint_strings(p, W, H, main, hot)
        self._paint_hands(p, W, H, main, hot)
        p.setPen(main)
        p.setFont(QFont("Segoe UI", 10, QFont.Weight.DemiBold))
        title = "HOLO LAB · BUILD" if self.mode == "build" else \
            f"HOLO LAB · STRINGS · {holo.INSTRUMENTS[self.strings.instrument].upper()}"
        p.drawText(QPointF(14, H - 14), title + "     1 build  2 strings  I instrument  S save  C clear  F full  Esc")
        problem = feed.problem if feed is not None else ""
        note = problem or (self.builder.message if self.mode == "build" else "")
        if note:
            p.setPen(hot)
            p.drawText(QRectF(10, H - 58, W - 20, 24), Qt.AlignmentFlag.AlignCenter, note)

    def _paint_build(self, p, W, H, main, hot):
        for kind, (x, y) in holo.TRAY.items():
            icon = holo.Shape(kind, x, y, 0.042)
            self._paint_shape(p, icon, W, H, main, 1.0)
        p.setPen(main)
        p.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold))
        for label, (x, y), col in (("SAVE", holo.SAVE, main), ("BIN", holo.BIN, QColor("#ff5d6c"))):
            p.setPen(QPen(col, 1.8))
            r = 0.06 * H
            p.drawEllipse(QPointF(x * W, y * H), r, r)
            p.drawText(QRectF(x * W - r, y * H - r, 2 * r, 2 * r), Qt.AlignmentFlag.AlignCenter, label)
        for s in self.builder.shapes:
            self._paint_shape(p, s, W, H, hot if s is self.builder.selected else main, 1.7)

    def _paint_shape(self, p, shape, W, H, colour, width):
        v = shape.vertices(W, H)
        _verts, faces, edges = holo._MESHES[shape.kind]
        fill = QColor(colour)
        fill.setAlpha(14)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(fill)
        for face in faces:
            p.drawPolygon(QPolygonF([QPointF(float(v[i][0]), float(v[i][1])) for i in face]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        lines = [QLineF(float(v[a][0]), float(v[a][1]), float(v[b][0]), float(v[b][1])) for a, b in edges]
        self._glow(p, lines, colour, width * 0.8)

    def _paint_strings(self, p, W, H, main, hot):
        now = time.monotonic()
        for i in range(len(holo.NOTES)):
            x = holo.string_x(i) * W
            amp = self.strings.shake[i] * 16
            colour = hot if now - self.strings.ringing[i] < 0.35 else main
            pts = []
            for k in range(25):
                u = k / 24
                y = (holo.STRING_TOP + (holo.STRING_BOTTOM - holo.STRING_TOP) * u) * H
                pts.append(QPointF(x + amp * math.sin(math.pi * u) * math.sin(now * 70 + i), y))
            self._glow(p, [QLineF(a, b) for a, b in zip(pts, pts[1:])], colour, 1.8)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(colour)
            for y in (holo.STRING_TOP, holo.STRING_BOTTOM):
                p.drawEllipse(QPointF(x, y * H), 5, 5)

    def _paint_hands(self, p, W, H, main, hot):
        feed = self.feed
        if feed is not None and feed.frame is not None:
            fh, fw = feed.frame.shape[:2]
            for hand in feed.found:
                pts = [QPointF((1 - x / fw) * W, y / fh * H) for x, y in hand["points"]]
                lines = [QLineF(pts[a], pts[b]) for bone in _BONES for a, b in zip(bone, bone[1:])]
                soft = QColor(main)
                soft.setAlpha(120)
                p.setPen(QPen(soft, 1.4))
                p.drawLines(lines)
        for h in self.hands:
            p.setPen(QPen(hot if h.pinch else main, 2))
            r = 9 if h.pinch else 17
            p.drawEllipse(QPointF(h.x * W, h.y * H), r, r)
            for x, y in h.tips:
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(main)
                p.drawEllipse(QPointF(x * W, y * H), 4, 4)
                p.setBrush(Qt.BrushStyle.NoBrush)
