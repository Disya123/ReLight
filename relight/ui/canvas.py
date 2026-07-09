"""Canvas wrapper: GL preview + draggable light markers overlay.

The GL widget renders the lit image; a transparent overlay on top paints the
light markers and handles hit-testing for drag. Light positions are in
normalized canvas space (x,y in [0,1]); the overlay converts to/from pixels.
"""

from __future__ import annotations

from typing import Optional

from PySide6.QtCore import Qt, Signal, QRectF, QPointF
from PySide6.QtGui import QColor, QPainter, QPen, QBrush, QFont, QPainterPath
from PySide6.QtWidgets import QWidget

from ..core.lights import Light
from ..render.gl.relight_widget import GLRelightWidget
from .state import AppState
from . import theme


class CanvasOverlay(QWidget):
    """Transparent overlay that draws light handles and handles drag."""

    light_dragged = Signal(int, float, float)  # (index, u, v)

    def __init__(self, state: AppState, parent: QWidget) -> None:
        super().__init__(parent)
        self.state = state
        self.setAttribute(Qt.WA_TransparentForMouseEvents, False)
        self.setAttribute(Qt.WA_NoSystemBackground, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self._dragging: Optional[int] = None
        self._hover: Optional[int] = None

    # --- geometry ----------------------------------------------------------
    def _image_rect(self) -> QRectF:
        """The GL widget fills the canvas; markers use the full widget rect."""
        return QRectF(0, 0, self.width(), self.height())

    def _to_uv(self, pos: QPointF) -> tuple[float, float]:
        r = self._image_rect()
        if r.width() <= 0 or r.height() <= 0:
            return (0.5, 0.5)
        u = (pos.x() - r.left()) / r.width()
        v = (pos.y() - r.top()) / r.height()
        return (max(0.0, min(1.0, u)), max(0.0, min(1.0, v)))

    def _to_px(self, u: float, v: float) -> QPointF:
        r = self._image_rect()
        return QPointF(r.left() + u * r.width(), r.top() + v * r.height())

    def _hit(self, pos: QPointF) -> Optional[int]:
        best = None
        best_d = 16.0  # px grab radius
        for i, light in enumerate(self.state.scene):
            if light.type == "ambient":
                continue
            p = self._to_px(light.position[0], light.position[1])
            d = (p - pos).manhattanLength()
            if d <= best_d:
                best_d = d
                best = i
        return best

    # --- mouse -------------------------------------------------------------
    def mousePressEvent(self, e) -> None:
        if e.button() != Qt.LeftButton:
            return
        idx = self._hit(e.position())
        if idx is None:
            return
        self._dragging = idx
        self.state.select(idx)
        e.accept()

    def mouseMoveEvent(self, e) -> None:
        if self._dragging is None:
            self._hover = self._hit(e.position())
            self.setCursor(Qt.OpenHandCursor if self._hover is not None else Qt.ArrowCursor)
            self.update()
            return
        u, v = self._to_uv(e.position())
        self.light_dragged.emit(self._dragging, u, v)
        self.update()
        e.accept()

    def mouseReleaseEvent(self, e) -> None:
        if self._dragging is not None and e.button() == Qt.LeftButton:
            self._dragging = None
            self.update()
            e.accept()

    # --- paint -------------------------------------------------------------
    def paintEvent(self, e) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        for i, light in enumerate(self.state.scene):
            if light.type == "ambient":
                continue
            self._draw_handle(p, i, light)
        p.end()

    def _draw_handle(self, p: QPainter, i: int, light: Light) -> None:
        pos = self._to_px(light.position[0], light.position[1])
        is_selected = (i == self.state.selected_index())
        is_dragging = (i == self._dragging)
        is_hover = (i == self._hover)

        # Glow ring (tinted, never neon) — subtle, only for selected/hover.
        if is_selected or is_hover:
            glow_color = QColor(theme.PALETTE["accent"])
            glow_color.setAlpha(40 if not is_selected else 70)
            p.setBrush(QBrush(glow_color))
            p.setPen(Qt.NoPen)
            p.drawEllipse(pos, 22, 22)

        # Filled dot in the light's color.
        col = QColor.fromRgbF(*[max(0.0, min(1.0, c)) for c in light.color])
        r = 7.0 if not is_dragging else 8.5
        p.setBrush(QBrush(col))
        ring = QColor(theme.PALETTE["text"]) if is_selected else QColor(theme.PALETTE["text_subtle"])
        p.setPen(QPen(ring, 1.4))
        p.drawEllipse(pos, r, r)

        # Label for the selected light.
        if is_selected:
            label = light.name
            f = theme.font(mono=False, size=10, weight=QFont.Weight.Bold)
            p.setFont(f)
            text_w = p.fontMetrics().horizontalAdvance(label) + 10
            text_h = p.fontMetrics().height() + 4
            tx = pos.x() + 12
            ty = pos.y() - text_h / 2
            bg = QColor(theme.PALETTE["surface_2"])
            bg.setAlpha(220)
            p.setBrush(bg)
            p.setPen(QPen(QColor(theme.PALETTE["border"]), 1))
            p.drawRoundedRect(QRectF(tx, ty, text_w, text_h), 4, 4)
            p.setPen(QColor(theme.PALETTE["text"]))
            p.drawText(QRectF(tx, ty, text_w, text_h), Qt.AlignCenter, label)


class Canvas(QWidget):
    """Composite: GL preview + overlay. Routes drag to AppState."""

    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.state = state
        self.gl = GLRelightWidget(self)
        self.overlay = CanvasOverlay(state, self)
        self.overlay.light_dragged.connect(self._on_drag)
        self.overlay.raise_()
        self._empty = True
        self._render_empty_state()

        state.image_changed.connect(self._on_image_changed)
        state.scene_changed.connect(self._on_scene_changed)
        state.light_values_changed.connect(self.gl.update)
        state.selection_changed.connect(self.overlay.update)

    def _render_empty_state(self) -> None:
        self._empty = not self.state.has_image()
        self.update()

    def resizeEvent(self, e) -> None:
        self.gl.setGeometry(self.rect())
        self.overlay.setGeometry(self.rect())
        self.overlay.raise_()
        super().resizeEvent(e)

    def _on_image_changed(self) -> None:
        b = self.state.bundle
        if b is None or not self.state.has_maps():
            self._empty = True
            return
        self._empty = False
        self.gl.set_maps(b.rgb, b.normals, b.depth)
        self._on_scene_changed()

    def _on_scene_changed(self) -> None:
        self.gl.set_scene(self.state.scene)
        self.overlay.update()

    def _on_drag(self, idx: int, u: float, v: float) -> None:
        light = self.state.scene[idx]
        self.state.update_selected(position=(u, v, light.position[2]))
        self.overlay.update()
