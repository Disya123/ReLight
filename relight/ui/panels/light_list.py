"""Light list panel: add/remove/reorder/select lights."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
    QVBoxLayout, QWidget, QMenu,
)
from PySide6.QtGui import QAction

from ..state import AppState
from .. import icons, theme
from ...core.lights import Light, LightType

_TYPE_ICON = {
    "point": "point",
    "directional": "directional",
    "ambient": "ambient",
}
_TYPE_LABEL = {
    "point": "Point",
    "directional": "Directional",
    "ambient": "Ambient",
}


class LightList(QFrame):
    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("lightlist")
        self.setProperty("class", "glass")
        self.state = state

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        header = QHBoxLayout()
        title = QLabel("Lights")
        title.setObjectName("title")
        header.addWidget(title)
        header.addStretch(1)
        self._add_btn = QPushButton()
        self._add_btn.setProperty("toolbutton", True)
        self._add_btn.setIcon(icons.make_icon("plus", color=theme.PALETTE["text"], size=16))
        self._add_btn.setToolTip("Add light")
        self._add_btn.clicked.connect(self._show_add_menu)
        header.addWidget(self._add_btn)
        lay.addLayout(header)

        self._list = QListWidget()
        self._list.setSpacing(2)
        self._list.itemSelectionChanged.connect(self._on_selection)
        lay.addWidget(self._list, 1)

        footer = QHBoxLayout()
        self._dup = QPushButton("Duplicate")
        self._dup.setProperty("toolbutton", True)
        self._dup.clicked.connect(self._duplicate)
        self._del = QPushButton("Remove")
        self._del.setProperty("toolbutton", True)
        self._del.clicked.connect(self._remove_selected)
        footer.addWidget(self._dup)
        footer.addWidget(self._del)
        lay.addLayout(footer)

        state.scene_changed.connect(self._rebuild)
        state.selection_changed.connect(self._sync_selection)
        state.light_values_changed.connect(self._refresh_rows)

        self._rebuild()

    # --- actions -----------------------------------------------------------
    def _show_add_menu(self) -> None:
        menu = QMenu(self)
        for t in ("point", "directional", "ambient"):
            label = {"point": "Point", "directional": "Directional",
                     "ambient": "Ambient"}[t]
            a = QAction(label, self)
            a.triggered.connect(lambda _=False, tt=t: self._add(tt))
            menu.addAction(a)
        menu.exec(self._add_btn.mapToGlobal(self._add_btn.rect().bottomLeft()))

    def _add(self, t: LightType) -> None:
        defaults = {
            "point": dict(position=(0.5, 0.5, 0.6), radius=0.05, intensity=1.2),
            "directional": dict(position=(0.4, -0.3, 0.9), intensity=1.0),
            "ambient": dict(intensity=0.25),
        }[t]
        self.state.add_light(Light(type=t, **defaults))

    def _duplicate(self) -> None:
        sel = self.state.selected_light()
        if sel is None:
            return
        import copy as _copy
        dup = _copy.deepcopy(sel)
        self.state.add_light(dup)

    def _remove_selected(self) -> None:
        idx = self.state.selected_index()
        if idx >= 0:
            self.state.remove_light(idx)

    # --- sync --------------------------------------------------------------
    def _rebuild(self) -> None:
        self._list.blockSignals(True)
        self._list.clear()
        for i, light in enumerate(self.state.scene):
            item = QListWidgetItem()
            widget = _LightRow(i, light)
            item.setSizeHint(widget.sizeHint())
            item.setData(Qt.UserRole, i)
            self._list.addItem(item)
            self._list.setItemWidget(item, widget)
        self._list.blockSignals(False)
        self._sync_selection(self.state.selected_index())

    def _refresh_rows(self) -> None:
        for i in range(self._list.count()):
            it = self._list.item(i)
            if it is None:
                continue
            widget = self._list.itemWidget(it)
            if isinstance(widget, _LightRow):
                widget.refresh(self.state.scene[i])

    def _sync_selection(self, idx: int) -> None:
        self._list.blockSignals(True)
        for i in range(self._list.count()):
            it = self._list.item(i)
            it.setSelected(i == idx)
        self._list.blockSignals(False)

    def _on_selection(self) -> None:
        items = self._list.selectedItems()
        if not items:
            return
        idx = items[0].data(Qt.UserRole)
        self.state.select(idx)


class _LightRow(QWidget):
    def __init__(self, index: int, light: Light) -> None:
        super().__init__()
        self.index = index
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(8)
        self._icon = QLabel()
        self._icon.setPixmap(icons.make_pixmap(
            _TYPE_ICON.get(light.type, "point"),
            color=theme.PALETTE["text_muted"], size=16,
        ))
        lay.addWidget(self._icon)
        col = QColor.fromRgbF(*[max(0, min(1, c)) for c in light.color])
        sw = QLabel()
        sw.setFixedSize(10, 10)
        sw.setStyleSheet(
            f"background-color: {col.name()}; border-radius: 5px; "
            "border: 1px solid #33363f;"
        )
        lay.addWidget(sw)
        self._swatch = sw
        text = QLabel(f"{light.name}  ·  {_TYPE_LABEL.get(light.type, light.type)}")
        lay.addWidget(text, 1)
        self._text = text
        self._intensity = QLabel(f"{light.intensity:.2f}")
        self._intensity.setObjectName("intensity")
        self._intensity.setStyleSheet("color: #5f626b; font-family: 'Geist Mono', monospace;")
        lay.addWidget(self._intensity)

    def refresh(self, light: Light) -> None:
        self._text.setText(f"{light.name}  ·  {_TYPE_LABEL.get(light.type, light.type)}")
        self._intensity.setText(f"{light.intensity:.2f}")
        col = QColor.fromRgbF(*[max(0, min(1, c)) for c in light.color])
        self._swatch.setStyleSheet(
            f"background-color: {col.name()}; border-radius: 5px; "
            "border: 1px solid #33363f;"
        )
