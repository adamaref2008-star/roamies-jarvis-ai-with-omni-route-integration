"""
core/handtrack.py — find your hands in a camera picture: 21 points per hand.

Runs the two hand models shipped in models/hands (OpenCV Model Zoo conversions of
MediaPipe Hands, Apache 2.0) with OpenCV's own DNN module, on this computer only.
Nothing to install beyond what the app already uses, and no picture leaves the PC.

    palm detector   finds a hand and which way it points
    landmark model  21 points inside that crop; while a hand stays in view its
                    last points give the next crop, so the detector rarely runs

Point order: 0 wrist, 1-4 thumb, 5-8 index, 9-12 middle, 13-16 ring, 17-20 little.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

MODELS = Path(__file__).resolve().parent.parent / "models" / "hands"
_PALM_PARTS = [0, 1, 2, 3, 5, 6, 9, 10, 13, 14, 17, 18]


def _anchors() -> np.ndarray:
    rows = []
    for grid, per in ((24, 2), (12, 6)):
        for y in range(grid):
            for x in range(grid):
                rows += [((x + 0.5) / grid, (y + 0.5) / grid)] * per
    return np.array(rows, np.float32)


def _roi(points: np.ndarray, low: int, high: int, scale: float, shift: float):
    """A square, turned so the hand points up: (centre, side, angle)."""
    d = points[high] - points[low]
    angle = math.atan2(d[0], -d[1])                       # 0 = fingers straight up
    c, s = math.cos(angle), math.sin(angle)
    rot = np.array([[c, -s], [s, c]], np.float32)
    local = points @ rot                                  # into the upright frame
    mn, mx = local.min(0), local.max(0)
    w, h = mx - mn
    centre = (mn + mx) / 2 + np.array([0.0, shift * h], np.float32)
    return centre @ rot.T, max(w, h) * scale, angle


class HandTracker:
    def __init__(self, max_hands: int = 2):
        import cv2
        self.cv2 = cv2
        self.palm = cv2.dnn.readNet(str(MODELS / "palm_detection_mediapipe_2023feb.onnx"))
        self.mark = cv2.dnn.readNet(str(MODELS / "handpose_estimation_mediapipe_2023feb.onnx"))
        self.anchors = _anchors()
        self.max_hands = max_hands
        self.rois: list = []
        self._since_detect = 0

    def _run(self, net, image: np.ndarray) -> list[np.ndarray]:
        net.setInput(image[None].astype(np.float32) / 255.0)     # 1 x H x W x 3, RGB
        return list(net.forward(net.getUnconnectedOutLayersNames()))

    def detect_palms(self, rgb: np.ndarray) -> list:
        h, w = rgb.shape[:2]
        side = max(h, w)
        pad = np.zeros((side, side, 3), np.uint8)
        px, py = (side - w) // 2, (side - h) // 2
        pad[py:py + h, px:px + w] = rgb
        out = self._run(self.palm, self.cv2.resize(pad, (192, 192)))
        deltas = next(o for o in out if o.shape[-1] == 18).reshape(-1, 18)
        scores = next(o for o in out if o.shape[-1] == 1).reshape(-1)
        scores = 1.0 / (1.0 + np.exp(-np.clip(scores, -60, 60)))
        keep = np.flatnonzero(scores > 0.6)
        if not keep.size:
            return []
        boxes, pts = [], []
        for i in keep:
            a = self.anchors[i]
            cx, cy = deltas[i, 0:2] / 192.0 + a
            bw, bh = deltas[i, 2:4] / 192.0
            boxes.append([float((cx - bw / 2) * side - px), float((cy - bh / 2) * side - py),
                          float(bw * side), float(bh * side)])
            kp = (deltas[i, 4:18].reshape(7, 2) / 192.0 + a) * side - (px, py)
            pts.append(kp.astype(np.float32))
        chosen = self.cv2.dnn.NMSBoxes(boxes, [float(scores[i]) for i in keep], 0.6, 0.3)
        rois = []
        for k in np.array(chosen).reshape(-1)[:self.max_hands]:
            x, y, bw, bh = boxes[k]
            corners = np.array([[x, y], [x + bw, y], [x + bw, y + bh], [x, y + bh]], np.float32)
            d = pts[k][2] - pts[k][0]                     # wrist → middle knuckle
            angle = math.atan2(d[0], -d[1])
            up = np.array([math.sin(angle), -math.cos(angle)], np.float32)
            rois.append((corners.mean(0) + up * bh * 0.5, max(bw, bh) * 2.6, angle))
        return rois

    def landmarks(self, rgb: np.ndarray, roi) -> dict | None:
        centre, side, angle = roi
        if side < 20:
            return None
        k = 224.0 / side
        m = self.cv2.getRotationMatrix2D((float(centre[0]), float(centre[1])), math.degrees(angle), k)
        m[0, 2] += 112 - centre[0]
        m[1, 2] += 112 - centre[1]
        out = self._run(self.mark, self.cv2.warpAffine(rgb, m, (224, 224)))
        pts, conf, handed = out[0], float(out[1].reshape(-1)[0]), float(out[2].reshape(-1)[0])
        if conf < 0.6:
            return None
        pts = pts.reshape(21, 3)
        inv = self.cv2.invertAffineTransform(m)
        xy = pts[:, :2] @ inv[:, :2].T + inv[:, 2]
        return {"points": xy.astype(np.float32), "score": conf, "right": handed > 0.5}

    def find(self, rgb: np.ndarray) -> list[dict]:
        """Hands in an RGB picture, points in its own pixels."""
        self._since_detect += 1
        rois = self.rois
        if not rois or (len(rois) < self.max_hands and self._since_detect > 8):
            self._since_detect = 0
            found = self.detect_palms(rgb)
            for r in found:
                if all(np.linalg.norm(r[0] - o[0]) > o[1] * 0.35 for o in rois):
                    rois = rois + [r]
        hands, nxt = [], []
        for r in rois[:self.max_hands]:
            hand = self.landmarks(rgb, r)
            if hand is None:
                continue
            if any(np.linalg.norm(hand["points"][9] - h["points"][9]) < r[1] * 0.2 for h in hands):
                continue                                  # the same hand found twice
            hands.append(hand)
            p = hand["points"]
            centre, side, angle = _roi(p[_PALM_PARTS], 0, _PALM_PARTS.index(9), 2.0, -0.1)
            nxt.append((centre, side, angle))
        self.rois = nxt
        return hands
