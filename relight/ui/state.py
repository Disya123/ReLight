"""Application state with Qt signals — the single source of truth.

The UI panels never mutate each other directly; they call methods on
:class:`AppState` and listen to its signals. This keeps the GL canvas, light
list, inspector, model selector and export panel in lock-step without prop
drilling.

State held here:
* the source RGB image + estimated depth/normal maps (+ their estimator names),
* the :class:`LightScene`,
* selection (which light is being edited),
* device label and async progress (estimate / HQ render).
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Optional

import numpy as np

from PySide6.QtCore import QObject, Signal

from ..core.lights import Light, LightScene
from ..core.device import device_label
from ..core.lights import LightType


@dataclass
class ImageBundle:
    rgb: np.ndarray            # (H,W,3) float32 [0,1]
    depth: Optional[np.ndarray] = None    # (H,W) float32 [0,1]
    normals: Optional[np.ndarray] = None  # (H,W,3) float32 [-1,1]
    depth_model: str = ""
    normals_model: str = ""
    path: str = ""


class AppState(QObject):
    # Emitted when the source image or its maps change (albedo/depth/normals).
    image_changed = Signal()
    # Emitted when the light scene changed (add/remove/replace/reorder).
    scene_changed = Signal()
    # Emitted when only values of the selected light changed (cheap update).
    light_values_changed = Signal()
    # Emitted when the selection index changes.
    selection_changed = Signal(int)
    # Async progress / status.
    progress = Signal(str, float)   # (message, fraction in [0,1]; 0 = indeterminate)
    device_changed = Signal(str)
    # HQ render result available.
    hq_result = Signal(object)      # np.ndarray or None

    def __init__(self) -> None:
        super().__init__()
        self.bundle: Optional[ImageBundle] = None
        self.scene: LightScene = LightScene()
        self._selected: int = -1
        self._device: str = device_label()
        self.depth_estimator_name: str = ""
        self.normals_estimator_name: str = ""

    # --- device ------------------------------------------------------------
    def device(self) -> str:
        return self._device

    def set_device(self, label: str) -> None:
        if label != self._device:
            self._device = label
            self.device_changed.emit(label)

    # --- image -------------------------------------------------------------
    def has_image(self) -> bool:
        return self.bundle is not None and self.bundle.rgb is not None

    def set_image(self, rgb: np.ndarray, path: str = "") -> None:
        self.bundle = ImageBundle(rgb=rgb, path=path)
        self.image_changed.emit()

    def set_maps(self, *, depth=None, normals=None, depth_model: str = "",
                 normals_model: str = "") -> None:
        if self.bundle is None:
            return
        if depth is not None:
            self.bundle.depth = depth
        if normals is not None:
            self.bundle.normals = normals
        if depth_model:
            self.bundle.depth_model = depth_model
            self.depth_estimator_name = depth_model
        if normals_model:
            self.bundle.normals_model = normals_model
            self.normals_estimator_name = normals_model
        self.image_changed.emit()

    def has_maps(self) -> bool:
        return (
            self.bundle is not None
            and self.bundle.depth is not None
            and self.bundle.normals is not None
        )

    # --- scene -------------------------------------------------------------
    def add_light(self, light: Optional[Light] = None, *, select: bool = True) -> None:
        light = light or Light(name=self._unique_name("Light"))
        self.scene.add(light)
        self.scene_changed.emit()
        if select:
            self.select(len(self.scene) - 1)

    def remove_light(self, idx: int) -> None:
        if not 0 <= idx < len(self.scene):
            return
        self.scene.remove(idx)
        if self._selected == idx:
            self.select(min(idx, len(self.scene) - 1))
        elif self._selected > idx:
            self.select(self._selected - 1)
        self.scene_changed.emit()

    def replace_light(self, idx: int, light: Light) -> None:
        if not 0 <= idx < len(self.scene):
            return
        self.scene.replace(idx, light)
        self.scene_changed.emit()

    def update_selected(self, **fields) -> None:
        """Mutate the selected light's fields in place; emit a cheap update."""
        if not self._selected_ok():
            return
        light = self.scene[self._selected]
        for k, v in fields.items():
            if k == "color":
                light.color = tuple(float(c) for c in v)
            elif k == "position":
                light.position = tuple(float(c) for c in v)
            elif hasattr(light, k):
                setattr(light, k, v)
        self.light_values_changed.emit()

    def selected_index(self) -> int:
        return self._selected

    def selected_light(self) -> Optional[Light]:
        if self._selected_ok():
            return self.scene[self._selected]
        return None

    def select(self, idx: int) -> None:
        if idx == self._selected:
            return
        if 0 <= idx < len(self.scene) or idx == -1:
            self._selected = idx
            self.selection_changed.emit(idx)

    def reset_scene_to_default(self) -> None:
        from .. import config
        self.scene = LightScene(lights=[Light.from_dict(d) for d in config.DEFAULT_LIGHTS])
        self._selected = 0 if self.scene else -1
        self.scene_changed.emit()
        self.selection_changed.emit(self._selected)

    # --- helpers -----------------------------------------------------------
    def _selected_ok(self) -> bool:
        return 0 <= self._selected < len(self.scene)

    def _unique_name(self, base: str) -> str:
        existing = {l.name for l in self.scene}
        i = len(self.scene) + 1
        name = f"{base} {i}"
        while name in existing:
            i += 1
            name = f"{base} {i}"
        return name

    def clone_scene(self) -> LightScene:
        return self.scene.clone()
