"""Light inspector: edit the selected light's type/color/intensity/radius/pos."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QFormLayout, QFrame, QHBoxLayout, QLabel,
    QPushButton, QSlider, QVBoxLayout, QWidget, QColorDialog,
)

from ..state import AppState
from .. import theme
from ...core.lights import LightType

_TYPE_LABELS = {"point": "Point", "directional": "Directional", "ambient": "Ambient"}
_LABEL_BY_TYPE = {v: k for k, v in _TYPE_LABELS.items()}


class _ColorButton(QPushButton):
    def __init__(self, color, on_change) -> None:
        super().__init__()
        self._color = color
        self._on_change = on_change
        self.setFixedHeight(28)
        self.clicked.connect(self._pick)
        self._refresh()

    def _pick(self) -> None:
        c = QColorDialog.getColor(
            QColor.fromRgbF(*[max(0, min(1, x)) for x in self._color]),
            self, "Light color", QColorDialog.ShowAlphaChannel,
        )
        if c.isValid():
            rgb = (c.redF(), c.greenF(), c.blueF())
            self._color = rgb
            self._refresh()
            self._on_change(rgb)

    def _refresh(self) -> None:
        c = QColor.fromRgbF(*[max(0, min(1, x)) for x in self._color])
        self.setText(c.name().upper())
        self.setStyleSheet(
            f"QPushButton {{ background-color: {c.name()}; color: "
            f"{'#062018' if c.lightnessF() > 0.5 else '#e6e7ea'}; "
            "border-radius: 6px; border: 1px solid #33363f; padding: 4px 8px; "
            "font-family: 'Geist Mono', monospace; font-size: 11px; }}"
        )


class LightInspector(QFrame):
    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("inspector")
        self.setProperty("class", "glass")
        self.state = state

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(10)

        title = QLabel("Inspector")
        title.setObjectName("title")
        lay.addWidget(title)

        self._empty = QLabel("No light selected")
        self._empty.setObjectName("muted")
        lay.addWidget(self._empty)

        self._form = QFormLayout()
        self._form.setSpacing(8)
        self._form.setLabelAlignment(Qt.AlignLeft)
        lay.addLayout(self._form, 1)

        self._type = QComboBox()
        for label in ("Point", "Directional", "Ambient"):
            self._type.addItem(label)
        self._type.currentIndexChanged.connect(self._on_type)

        self._color = _ColorButton((1, 1, 1), self._on_color)
        self._intensity = _spin(0.0, 20.0, 0.05, self._on_intensity)
        self._radius = _spin(0.0, 1.0, 0.01, self._on_radius)
        self._pos_x = _spin(-2.0, 2.0, 0.01, lambda v: self._on_pos(0, v))
        self._pos_y = _spin(-2.0, 2.0, 0.01, lambda v: self._on_pos(1, v))
        self._pos_z = _spin(-2.0, 2.0, 0.01, lambda v: self._on_pos(2, v))

        self._form.addRow(_section_label("Type"), self._type)
        self._form.addRow(_section_label("Color"), self._color)
        self._form.addRow(_section_label("Intensity"), self._intensity)
        self._form.addRow(_section_label("Radius"), self._radius)
        self._form.addRow(_section_label("Position X"), self._pos_x)
        self._form.addRow(_section_label("Position Y"), self._pos_y)
        self._form.addRow(_section_label("Position Z"), self._pos_z)

        lay.addStretch(1)

        # HQ render + export actions live here for layout economy.
        lay.addWidget(_hr())
        self._hq_btn = QPushButton("  Render HQ")
        self._hq_btn.setObjectName("accent")
        self._hq_btn.setCursor(Qt.PointingHandCursor)
        lay.addWidget(self._hq_btn)

        state.selection_changed.connect(self._refresh)
        state.light_values_changed.connect(self._refresh)
        state.scene_changed.connect(self._refresh)
        self._refresh(state.selected_index())

    def hq_button(self) -> QPushButton:
        return self._hq_btn

    # --- sync --------------------------------------------------------------
    def _refresh(self, *_) -> None:
        light = self.state.selected_light()
        if light is None:
            self._empty.show()
            self._form.setEnabled(False)
            return
        self._empty.hide()
        self._form.setEnabled(True)
        self._type.blockSignals(True)
        self._type.setCurrentText(_TYPE_LABELS.get(light.type, "Point"))
        self._type.blockSignals(False)
        self._color._color = tuple(light.color)
        self._color._refresh()
        self._intensity.setValue(light.intensity)
        self._radius.setValue(light.radius)
        self._pos_x.setValue(light.position[0])
        self._pos_y.setValue(light.position[1])
        self._pos_z.setValue(light.position[2])
        # Radius is meaningless for ambient/directional.
        self._radius.setEnabled(light.type == "point")
        # Position Z only meaningful for point.
        self._pos_z.setEnabled(light.type != "ambient")

    # --- handlers ----------------------------------------------------------
    def _on_type(self, idx: int) -> None:
        label = self._type.itemText(idx)
        self.state.update_selected(type=_LABEL_BY_TYPE[label])

    def _on_color(self, rgb) -> None:
        self.state.update_selected(color=rgb)

    def _on_intensity(self, v: float) -> None:
        self.state.update_selected(intensity=v)

    def _on_radius(self, v: float) -> None:
        self.state.update_selected(radius=v)

    def _on_pos(self, axis: int, v: float) -> None:
        light = self.state.selected_light()
        if light is None:
            return
        pos = list(light.position)
        pos[axis] = v
        self.state.update_selected(position=tuple(pos))


def _section_label(text: str) -> QLabel:
    lbl = QLabel(text)
    lbl.setStyleSheet(
        "color: #5f626b; font-size: 11px; letter-spacing: 0.06em; "
        "text-transform: uppercase;"
    )
    return lbl


def _hr() -> QFrame:
    f = QFrame()
    f.setFrameShape(QFrame.HLine)
    f.setStyleSheet("color: #262932; background-color: #262932; max-height: 1px;")
    return f


def _spin(lo: float, hi: float, step: float, on_change) -> QDoubleSpinBox:
    s = QDoubleSpinBox()
    s.setRange(lo, hi)
    s.setSingleStep(step)
    s.setDecimals(3)
    s.setKeyboardTracking(False)
    s.valueChanged.connect(on_change)
    s.setStyleSheet(
        "QDoubleSpinBox { font-family: 'Geist Mono', 'Consolas', monospace; }"
    )
    return s
