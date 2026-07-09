"""Model selector panel: pick depth / normals estimator and device indicator."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QVBoxLayout, QPushButton,
)

from ..state import AppState
from .. import theme, icons
from ...core import bootstrap
from ...core.device import device_label


class ModelSelector(QFrame):
    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("models")
        self.setProperty("class", "glass")
        self.state = state

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        title = QLabel("Models")
        title.setObjectName("title")
        lay.addWidget(title)

        bootstrap.bootstrap()
        self._depth = _model_combo("depth", state)
        self._normals = _model_combo("normals", state)
        lay.addWidget(_field("Depth", self._depth))
        lay.addWidget(_field("Normals", self._normals))

        lay.addSpacing(6)
        dev_row = QHBoxLayout()
        dev_row.setSpacing(6)
        dev_row.addWidget(icons.make_pixmap(
            "device", color=theme.PALETTE["text_muted"], size=14,
        ).label() if False else QLabel())
        dev_lbl = QLabel()
        dev_lbl.setObjectName("devicelabel")
        dev_lbl.setStyleSheet(
            "color: #5f626b; font-family: 'Geist Mono', monospace; font-size: 11px;"
        )
        dev_lbl.setText(f"device · {state.device().lower()}")
        dev_row.addWidget(dev_lbl)
        dev_row.addStretch(1)
        self._device_dot = QLabel()
        self._device_dot.setFixedSize(8, 8)
        self._device_dot.setStyleSheet(
            f"background-color: {theme.PALETTE['accent']}; border-radius: 4px;"
        )
        dev_row.addWidget(self._device_dot)
        lay.addLayout(dev_row)
        self._device_label = dev_lbl

        lay.addStretch(1)
        self._reestimate = QPushButton("Re-estimate")
        self._reestimate.setProperty("toolbutton", True)
        lay.addWidget(self._reestimate)

        state.device_changed.connect(self._on_device)
        self._depth.currentTextChanged.connect(self._on_depth)
        self._normals.currentTextChanged.connect(self._on_normals)

    def reestimate_button(self) -> QPushButton:
        return self._reestimate

    def depth_combo(self) -> QComboBox:
        return self._depth

    def normals_combo(self) -> QComboBox:
        return self._normals

    def _on_device(self, label: str) -> None:
        self._device_label.setText(f"device · {label.lower()}")

    def _on_depth(self, name: str) -> None:
        self.state.depth_estimator_name = name

    def _on_normals(self, name: str) -> None:
        self.state.normals_estimator_name = name


def _field(label: str, widget) -> QFrame:
    f = QFrame()
    lay = QVBoxLayout(f)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(4)
    lbl = QLabel(label.upper())
    lbl.setStyleSheet(
        "color: #5f626b; font-size: 10px; letter-spacing: 0.08em; "
        "text-transform: uppercase;"
    )
    lay.addWidget(lbl)
    lay.addWidget(widget)
    return f


def _model_combo(kind: str, state: AppState) -> QComboBox:
    from ...core.estimator import list_estimators
    combo = QComboBox()
    for spec in list_estimators(kind):
        combo.addItem(spec.name)
    # Select the default for the kind.
    from ...core.estimator import get_default
    default = get_default(kind)
    if default is not None:
        combo.setCurrentText(default.name)
    return combo
