"""Thumbnail strip: albedo | normals | depth | lit preview.

Each thumbnail is a small QLabel showing a downscaled QPixmap. The strip doubles
as a view selector (click to make that channel the main canvas overlay).
"""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget, QPushButton,
)

from ..state import AppState
from .. import icons
from ... import io as imgio


def _rgb_to_pixmap(rgb: np.ndarray, w: int = 96) -> QPixmap:
    arr = np.clip(rgb, 0.0, 1.0)
    h = max(1, int(round(arr.shape[0] * (w / arr.shape[1]))))
    from PIL import Image
    pil = Image.fromarray((arr * 255 + 0.5).astype(np.uint8)).resize(
        (w, h), Image.LANCZOS
    )
    data = np.asarray(pil)
    h, w2 = data.shape[:2]
    qimg = QImage(data.tobytes(), w2, h, 3 * w2, QImage.Format_RGB888)
    return QPixmap.fromImage(qimg.copy())


def _normals_to_pixmap(n: np.ndarray, w: int = 96) -> QPixmap:
    vis = (np.asarray(n, dtype=np.float32) + 1.0) * 0.5
    return _rgb_to_pixmap(vis, w)


def _depth_to_pixmap(d: np.ndarray, w: int = 96) -> QPixmap:
    d = np.clip(np.asarray(d, dtype=np.float32), 0.0, 1.0)
    gray = np.repeat(d[..., None], 3, axis=-1)
    return _rgb_to_pixmap(gray, w)


class _Thumb(QFrame):
    selected = Signal(str)
    _labels = {
        "albedo": "Albedo",
        "normals": "Normals",
        "depth": "Depth",
        "lit": "Lit",
    }

    def __init__(self, key: str, parent=None) -> None:
        super().__init__(parent)
        self.key = key
        self.setFrameShape(QFrame.NoFrame)
        self.setProperty("class", "thumb")
        self.setCursor(Qt.PointingHandCursor)
        self._selected = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        self._image = QLabel()
        self._image.setFixedSize(96, 64)
        self._image.setAlignment(Qt.AlignCenter)
        self._image.setStyleSheet(
            f"background-color: #1a1c22; border-radius: 8px; border: 1px solid #262932;"
        )
        lay.addWidget(self._image)
        cap = QLabel(self._labels[key])
        cap.setObjectName("thumbcap")
        cap.setStyleSheet(
            "color: #5f626b; font-size: 10px; letter-spacing: 0.08em; "
            "text-transform: uppercase;"
        )
        cap.setAlignment(Qt.AlignCenter)
        lay.addWidget(cap)
        self._caption = cap

    def set_array(self, arr) -> None:
        if arr is None:
            self._image.setText("—")
            return
        if self.key == "normals":
            pm = _normals_to_pixmap(arr, 96)
        elif self.key == "depth":
            pm = _depth_to_pixmap(arr, 96)
        else:
            pm = _rgb_to_pixmap(arr, 96)
        self._image.setPixmap(pm)

    def set_selected(self, on: bool) -> None:
        self._selected = on
        border = "#34d399" if on else "#262932"
        self._image.setStyleSheet(
            f"background-color: #1a1c22; border-radius: 8px; border: 1px solid {border};"
        )
        self._caption.setStyleSheet(
            f"color: {'#34d399' if on else '#5f626b'}; font-size: 10px; "
            "letter-spacing: 0.08em; text-transform: uppercase;"
        )

    def mousePressEvent(self, e) -> None:
        self.selected.emit(self.key)


class Thumbnails(QFrame):
    view_changed = Signal(str)

    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("thumbnails")
        self.setProperty("class", "glass")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(10)
        self._state = state
        self._thumbs = {}
        for key in ("albedo", "normals", "depth", "lit"):
            t = _Thumb(key)
            t.selected.connect(self._on_select)
            lay.addWidget(t)
            self._thumbs[key] = t
        lay.addStretch(1)
        self._active = "lit"
        self._thumbs["lit"].set_selected(True)
        state.image_changed.connect(self.refresh)
        state.scene_changed.connect(self.refresh_lit)

    def _on_select(self, key: str) -> None:
        self._active = key
        for k, t in self._thumbs.items():
            t.set_selected(k == key)
        self.view_changed.emit(key)

    def active_view(self) -> str:
        return self._active

    def refresh(self) -> None:
        b = self._state.bundle
        if b is None:
            for t in self._thumbs.values():
                t.set_array(None)
            return
        self._thumbs["albedo"].set_array(b.rgb)
        self._thumbs["normals"].set_array(b.normals)
        self._thumbs["depth"].set_array(b.depth)
        self.refresh_lit()

    def refresh_lit(self) -> None:
        """Show a tiny numpy Lambertian preview as the 'lit' thumbnail."""
        b = self._state.bundle
        if b is None or b.normals is None:
            self._thumbs["lit"].set_array(None)
            return
        from ...render.gl.numpy_reference import render_lambertian
        try:
            lit = render_lambertian(
                b.rgb, b.normals, self._state.scene,
                ambient_intensity=0.05, specular_strength=0.1,
            )
        except Exception:
            lit = b.rgb
        self._thumbs["lit"].set_array(lit)
