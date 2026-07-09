"""UI smoke tests — require a QApplication (pytest-qt)."""

import os
import numpy as np
import pytest

pytest.importorskip("PySide6")
pytest.importorskip("pytestqt")

from relight.ui.state import AppState
from relight.core.lights import Light


def _app(qtbot):
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def test_state_signals(qtbot):
    app = _app(qtbot)
    state = AppState()
    # add_light with select=True emits both scene_changed and selection_changed.
    with qtbot.waitSignal(state.scene_changed, timeout=500):
        state.add_light(Light(type="point", name="key"))
    assert len(state.scene) == 1
    assert state.selected_index() == 0
    with qtbot.waitSignal(state.light_values_changed, timeout=500):
        state.update_selected(intensity=2.0)
    assert state.selected_light().intensity == 2.0


def test_light_list_rebuilds(qtbot):
    app = _app(qtbot)
    from relight.ui.panels.light_list import LightList
    state = AppState()
    state.add_light(Light(type="point", name="a"))
    state.add_light(Light(type="directional", name="b"))
    panel = LightList(state)
    qtbot.addWidget(panel)
    assert panel._list.count() == 2
    state.remove_light(0)
    panel._rebuild()
    assert panel._list.count() == 1


def test_inspector_reflects_selection(qtbot):
    app = _app(qtbot)
    from relight.ui.panels.light_inspector import LightInspector
    state = AppState()
    state.add_light(Light(type="point", intensity=1.5, color=(0.2, 0.4, 0.6)))
    panel = LightInspector(state)
    qtbot.addWidget(panel)
    assert pytest.approx(panel._intensity.value(), abs=1e-3) == 1.5


def test_main_window_constructs(qtbot):
    """Build the full window; it must not crash and must have a canvas."""
    app = _app(qtbot)
    from relight.ui.main_window import MainWindow
    win = MainWindow()
    qtbot.addWidget(win)
    assert win.canvas is not None
    assert win.light_list is not None
    assert win.inspector is not None
    assert win.thumbnails is not None
    assert "device" in win._device_label.text()


def test_set_image_updates_state(qtbot):
    app = _app(qtbot)
    from relight.ui.main_window import MainWindow
    win = MainWindow()
    qtbot.addWidget(win)
    rgb = np.zeros((64, 64, 3), dtype=np.float32)
    win.state.set_image(rgb, path="x.png")
    assert win.state.has_image()
    assert win.state.bundle.path == "x.png"
