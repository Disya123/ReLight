"""Export panel: save lit result and/or maps (depth/normals)."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QFrame, QHBoxLayout, QLabel,
    QPushButton, QVBoxLayout, QWidget,
)

from ..state import AppState
from .. import theme, icons
from ...io import image_io


class ExportPanel(QFrame):
    def __init__(self, state: AppState, parent=None) -> None:
        super().__init__(parent)
        self.setObjectName("export")
        self.setProperty("class", "glass")
        self.state = state

        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)

        title = QLabel("Export")
        title.setObjectName("title")
        lay.addWidget(title)

        self._format = QComboBox()
        self._format.addItem("PNG (.png)", "png")
        self._format.addItem("JPEG (.jpg)", "jpg")
        lay.addWidget(_field("Format", self._format))

        self._chk_lit = QCheckBox("Lit result")
        self._chk_lit.setChecked(True)
        self._chk_depth = QCheckBox("Depth map (16-bit PNG)")
        self._chk_normals = QCheckBox("Normal map (RGB)")
        lay.addWidget(self._chk_lit)
        lay.addWidget(self._chk_depth)
        lay.addWidget(self._chk_normals)

        lay.addSpacing(4)
        self._btn = QPushButton("  Export…")
        self._btn.setObjectName("accent")
        self._btn.setCursor(Qt.PointingHandCursor)
        self._btn.clicked.connect(self._on_export)
        lay.addWidget(self._btn)

        lay.addStretch(1)
        self._status = QLabel("")
        self._status.setStyleSheet("color: #5f626b; font-size: 11px;")
        lay.addWidget(self._status)

    def set_lit_image(self, rgb) -> None:
        """Provide the current lit preview (numpy) to export."""
        self._lit = rgb

    def _on_export(self) -> None:
        if self.state.bundle is None:
            self._status.setText("Nothing to export.")
            return
        default_name = Path(self.state.bundle.path or "relight").stem
        out_dir = QFileDialog.getExistingDirectory(self, "Choose export folder")
        if not out_dir:
            return
        out_dir = Path(out_dir)
        ext = self._format.currentData()
        saved = []
        if self._chk_lit.isChecked():
            lit = getattr(self, "_lit", None) or self.state.bundle.rgb
            p = out_dir / f"{default_name}_lit.{ext}"
            image_io.save_rgb(p, lit)
            saved.append(p.name)
        if self._chk_depth.isChecked() and self.state.bundle.depth is not None:
            p = out_dir / f"{default_name}_depth.png"
            image_io.save_depth16(p, self.state.bundle.depth)
            saved.append(p.name)
        if self._chk_normals.isChecked() and self.state.bundle.normals is not None:
            p = out_dir / f"{default_name}_normals.png"
            image_io.save_normals(p, self.state.bundle.normals)
            saved.append(p.name)
        if saved:
            self._status.setText(f"Saved {len(saved)} file(s).")
        else:
            self._status.setText("Select at least one output.")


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
