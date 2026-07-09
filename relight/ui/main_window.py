"""Main window: three-column layout, menu bar, status bar, wiring.

Asymmetric layout (no generic 3-equal-card row): a wide center canvas flanked by
a narrow left rail (lights + models + thumbnails) and a right rail (inspector +
export). The rails are sized via stretch factors so the canvas dominates.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFileDialog, QFrame, QHBoxLayout, QLabel, QMainWindow, QProgressBar,
    QPushButton, QSplitter, QStatusBar, QVBoxLayout, QWidget, QSizePolicy,
)

from .state import AppState
from .canvas import Canvas
from .panels.light_list import LightList
from .panels.light_inspector import LightInspector
from .panels.model_selector import ModelSelector
from .panels.export_panel import ExportPanel
from .panels.thumbnails import Thumbnails
from .workers import EstimateWorker, HQRenderWorker, WorkerRunner
from . import theme
from ..io import image_io
from .. import config
from ..core.device import device_label


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("ReLight")
        self.resize(1400, 900)
        self.setMinimumSize(1000, 640)
        self.setObjectName("root")

        self.state = AppState()
        self._runner = WorkerRunner()
        self._hq_runner = WorkerRunner()

        self._build_menu()
        self._build_central()
        self._build_statusbar()
        self._wire_signals()
        self._apply_theme()

        # Seed an empty state.
        self.state.reset_scene_to_default()

    # --- theme -------------------------------------------------------------
    def _apply_theme(self) -> None:
        self.setStyleSheet(theme.QSS)
        self.setPalette(_palette())

    # --- menu --------------------------------------------------------------
    def _build_menu(self) -> None:
        mb = self.menuBar()
        mfile = mb.addMenu("File")
        a_open = QAction("Open image…", self)
        a_open.setShortcut(QKeySequence.Open)
        a_open.triggered.connect(self._open_image)
        mfile.addAction(a_open)
        a_save_proj = QAction("Save project…", self)
        a_save_proj.setShortcut(QKeySequence("Ctrl+Shift+S"))
        a_save_proj.triggered.connect(self._save_project)
        mfile.addAction(a_save_proj)
        mfile.addSeparator()
        a_quit = QAction("Quit", self)
        a_quit.setShortcut(QKeySequence.Quit)
        a_quit.triggered.connect(self.close)
        mfile.addAction(a_quit)

        mlight = mb.addMenu("Lights")
        a_add_point = QAction("Add point", self)
        a_add_point.triggered.connect(lambda: self.state.add_light())
        mlight.addAction(a_add_point)
        a_reset = QAction("Reset to default", self)
        a_reset.triggered.connect(self.state.reset_scene_to_default)
        mlight.addAction(a_reset)

        mhelp = mb.addMenu("Help")
        a_about = QAction("About", self)
        a_about.triggered.connect(self._show_about)
        mhelp.addAction(a_about)

    # --- central layout ----------------------------------------------------
    def _build_central(self) -> None:
        central = QWidget()
        central.setObjectName("root")
        outer = QVBoxLayout(central)
        outer.setContentsMargins(8, 8, 8, 8)
        outer.setSpacing(8)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setHandleWidth(8)
        splitter.setChildrenCollapsible(False)

        # Left rail.
        left = QFrame()
        left.setProperty("class", "glass")
        left.setMinimumWidth(260)
        left.setMaximumWidth(360)
        ll = QVBoxLayout(left)
        ll.setContentsMargins(12, 12, 12, 12)
        ll.setSpacing(10)
        self.light_list = LightList(self.state)
        ll.addWidget(self.light_list, 1)
        self.model_selector = ModelSelector(self.state)
        ll.addWidget(self.model_selector)
        self.thumbnails = Thumbnails(self.state)
        ll.addWidget(self.thumbnails)
        splitter.addWidget(left)

        # Center canvas (asymmetric: it takes the most space).
        center = QFrame()
        cl = QVBoxLayout(center)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(6)
        self.canvas = Canvas(self.state)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        cl.addWidget(self.canvas, 1)
        # Toolbar below canvas: view toggles + fit.
        tb = QHBoxLayout()
        tb.setSpacing(6)
        self._view_label = QLabel("view · lit")
        self._view_label.setStyleSheet(
            "color: #5f626b; font-family: 'Geist Mono', monospace; font-size: 11px;"
        )
        tb.addWidget(self._view_label)
        tb.addStretch(1)
        splitter.addWidget(center)

        # Right rail.
        right = QFrame()
        right.setProperty("class", "glass")
        right.setMinimumWidth(280)
        right.setMaximumWidth(360)
        rl = QVBoxLayout(right)
        rl.setContentsMargins(12, 12, 12, 12)
        rl.setSpacing(10)
        self.inspector = LightInspector(self.state)
        rl.addWidget(self.inspector, 1)
        self.export_panel = ExportPanel(self.state)
        rl.addWidget(self.export_panel)
        splitter.addWidget(right)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setStretchFactor(2, 0)
        splitter.setSizes([300, 800, 320])
        outer.addWidget(splitter, 1)
        self.setCentralWidget(central)

        self.thumbnails.view_changed.connect(self._on_view_changed)

    # --- status bar --------------------------------------------------------
    def _build_statusbar(self) -> None:
        sb = QStatusBar()
        self.setStatusBar(sb)
        self._device_label = QLabel(f"device · {self.state.device().lower()}")
        sb.addPermanentWidget(self._device_label)
        self._progress = QProgressBar()
        self._progress.setFixedWidth(220)
        self._progress.setRange(0, 100)
        self._progress.setVisible(False)
        sb.addPermanentWidget(self._progress)
        self._status_msg = QLabel("Ready")
        sb.addWidget(self._status_msg, 1)

    # --- wiring ------------------------------------------------------------
    def _wire_signals(self) -> None:
        self.state.progress.connect(self._on_progress)
        self.inspector.hq_button().clicked.connect(self._run_hq)
        self.model_selector.reestimate_button().clicked.connect(self._reestimate)

    # --- actions -----------------------------------------------------------
    def _open_image(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Open image", "", "Images (*.png *.jpg *.jpeg *.bmp *.webp)"
        )
        if not path:
            return
        try:
            rgb, _ = image_io.load_rgb(path)
        except Exception as e:
            self._status_msg.setText(f"Open failed: {e}")
            return
        # Downscale for preview, keep originals for export.
        preview = image_io.resize_long_edge(rgb, config.PREVIEW_MAX_EDGE)
        self.state.set_image(preview, path=path)
        self.state.reset_scene_to_default()
        self._run_estimate()

    def _run_estimate(self) -> None:
        if not self.state.has_image():
            return
        worker = EstimateWorker(
            self.state.bundle.rgb,
            self.state.depth_estimator_name or "",
            self.state.normals_estimator_name or "",
        )
        self._runner.start(worker, self._wire_estimate)
        self._status_msg.setText("Estimating maps…")

    def _wire_estimate(self, worker: EstimateWorker) -> None:
        worker.progress.connect(self._on_progress)
        worker.finished.connect(self._on_estimate_done)
        worker.failed.connect(self._on_estimate_failed)
        QTimer.singleShot(0, worker.run)

    def _reestimate(self) -> None:
        self._run_estimate()

    def _on_estimate_done(self, depth, normals, depth_model, normals_model) -> None:
        self.state.set_maps(depth=depth, normals=normals,
                            depth_model=depth_model, normals_model=normals_model)
        self._progress.setVisible(False)
        self._status_msg.setText(f"Maps ready · {depth_model} / {normals_model}")

    def _on_estimate_failed(self, msg: str) -> None:
        self._progress.setVisible(False)
        self._status_msg.setText(f"Estimate failed: {msg.splitlines()[0]}")

    def _run_hq(self) -> None:
        if not self.state.has_image():
            return
        worker = HQRenderWorker(
            self.state.bundle.rgb, self.state.scene.clone(), strength=1.0,
        )
        self._hq_runner.start(worker, self._wire_hq)
        self._status_msg.setText("Rendering HQ…")

    def _wire_hq(self, worker: HQRenderWorker) -> None:
        worker.progress.connect(self._on_progress)
        worker.finished.connect(self._on_hq_done)
        worker.failed.connect(self._on_hq_failed)
        QTimer.singleShot(0, worker.run)

    def _on_hq_done(self, rgb) -> None:
        self.state.hq_result.emit(rgb)
        self.export_panel.set_lit_image(rgb)
        self._progress.setVisible(False)
        self._status_msg.setText("HQ render complete.")

    def _on_hq_failed(self, msg: str) -> None:
        self._progress.setVisible(False)
        self._status_msg.setText(f"HQ failed: {msg.splitlines()[0]}")

    def _on_progress(self, stage: str, frac: float) -> None:
        self._progress.setVisible(True)
        if frac <= 0:
            self._progress.setRange(0, 0)
        else:
            self._progress.setRange(0, 100)
            self._progress.setValue(int(frac * 100))
        self._status_msg.setText(stage)

    def _on_view_changed(self, key: str) -> None:
        self._view_label.setText(f"view · {key}")

    def _save_project(self) -> None:
        if not self.state.has_image():
            self._status_msg.setText("Open an image first.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save project", "untitled.relight", "ReLight project (*.relight)"
        )
        if not path:
            return
        from ..io import project_io
        project_io.save_project(
            path, image_path=self.state.bundle.path,
            depth_model=self.state.bundle.depth_model,
            normals_model=self.state.bundle.normals_model,
            scene=self.state.scene,
        )
        self._status_msg.setText(f"Saved {Path(path).name}")

    def _show_about(self) -> None:
        from PySide6.QtWidgets import QMessageBox
        QMessageBox.about(
            self, "About ReLight",
            "<h3>ReLight</h3>"
            "<p>Relight photographs from estimated normal and depth maps.</p>"
            "<p style='color:#9a9da6'>Interactive OpenGL preview · IC-Light HQ pass</p>",
        )


def _palette():
    from PySide6.QtGui import QPalette, QColor
    p = QPalette()
    p.setColor(QPalette.Window, QColor(theme.PALETTE["bg"]))
    p.setColor(QPalette.Base, QColor(theme.PALETTE["surface"]))
    p.setColor(QPalette.AlternateBase, QColor(theme.PALETTE["surface_2"]))
    p.setColor(QPalette.Text, QColor(theme.PALETTE["text"]))
    p.setColor(QPalette.WindowText, QColor(theme.PALETTE["text"]))
    p.setColor(QPalette.Highlight, QColor(theme.PALETTE["accent"]))
    p.setColor(QPalette.HighlightedText, QColor(theme.PALETTE["accent_fg"]))
    return p
