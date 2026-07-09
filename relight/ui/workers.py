"""Background workers for estimation and HQ rendering.

Keeps the GUI responsive: depth/normal estimation and IC-Light run on worker
threads, posting results back to :class:`AppState` on the main thread.

Design:
* :class:`EstimateWorker` runs the estimator *chain* for depth and normals,
  using the cache to skip work. Progress is reported as fractions.
* :class:`HQRenderWorker` runs IC-Light from the current light scene.
Both are QObjects with Qt signals moved to a QThread, so callers create them,
connect signals, then ``moveToThread`` + ``start``.
"""

from __future__ import annotations

import traceback
from typing import Optional

import numpy as np

from PySide6.QtCore import QObject, QThread, Signal

from ..core import bootstrap
from ..core.cache import image_hash, get as cache_get, put as cache_put
from ..core.estimator import build_chain
from ..core.lights import LightScene
from ..render.iclight import env_from_lights


class EstimateWorker(QObject):
    """Run depth + normals estimators in the background."""

    progress = Signal(str, float)  # (stage, fraction)
    finished = Signal(object, object, str, str)  # (depth, normals, depth_model, normals_model)
    failed = Signal(str)

    def __init__(self, rgb: np.ndarray, depth_model: str, normals_model: str) -> None:
        super().__init__()
        self._rgb = rgb
        self._depth_model = depth_model
        self._normals_model = normals_model
        self._hash = image_hash(rgb)
        self._cancelled = False

    def cancel(self) -> None:
        self._cancelled = True

    def run(self) -> None:
        try:
            bootstrap.bootstrap()
            self.progress.emit("Depth", 0.05)
            depth, d_name = self._run_chain("depth", self._depth_model)
            if self._cancelled:
                return
            self.progress.emit("Normals", 0.55)
            normals, n_name = self._run_chain("normals", self._normals_model)
            if self._cancelled:
                return
            self.progress.emit("Done", 1.0)
            self.finished.emit(depth, normals, d_name, n_name)
        except Exception as e:
            self.failed.emit(f"{type(e).__name__}: {e}\n{traceback.format_exc()}")

    def _run_chain(self, kind: str, requested: str) -> tuple[Optional[np.ndarray], str]:
        chain = build_chain(kind, requested)
        if not chain:
            raise RuntimeError(f"no {kind} estimator registered")
        last_err: Optional[Exception] = None
        for est in chain:
            if self._cancelled:
                return None, ""
            cached = cache_get(self._hash, kind, est.name)
            if cached is not None:
                return cached, est.name
            try:
                if not est.is_available():
                    last_err = RuntimeError(f"{est.name} not available")
                    continue
                result = est.estimate(self._rgb)
                cache_put(self._hash, kind, est.name, result)
                return result, est.name
            except Exception as e:  # try the next estimator in the chain
                last_err = e
                continue
        if last_err is not None:
            raise last_err
        raise RuntimeError(f"all {kind} estimators failed")


class HQRenderWorker(QObject):
    """Run IC-Light HQ relight in the background."""

    progress = Signal(str, float)
    finished = Signal(object)  # np.ndarray or None
    failed = Signal(str)

    def __init__(self, rgb: np.ndarray, scene: LightScene, strength: float = 1.0) -> None:
        super().__init__()
        self._rgb = rgb
        self._scene = scene
        self._strength = strength

    def run(self) -> None:
        try:
            from ..render.iclight.renderer import ICLightRenderer
            self.progress.emit("Loading IC-Light", 0.1)
            r = ICLightRenderer()
            if not r.is_available():
                self.failed.emit("IC-Light is not available (check torch/diffusers install).")
                return
            self.progress.emit("Building environment", 0.3)
            env = env_from_lights(self._scene)
            self.progress.emit("Rendering", 0.5)
            out = r.relight(self._rgb, env, strength=self._strength)
            self.progress.emit("Done", 1.0)
            self.finished.emit(out)
        except Exception as e:
            self.failed.emit(f"{type(e).__name__}: {e}\n{traceback.format_exc()}")


class WorkerRunner:
    """Convenience wrapper: owns a QThread + worker, tears down on finish."""

    def __init__(self) -> None:
        self._thread: Optional[QThread] = None
        self._worker: Optional[QObject] = None

    def is_running(self) -> bool:
        return self._thread is not None and self._thread.isRunning()

    def start(self, worker: QObject, slot) -> None:
        """Start ``worker`` on a fresh thread; ``slot(worker)`` wires signals."""
        if self.is_running():
            self.stop()
        self._thread = QThread()
        self._worker = worker
        worker.moveToThread(self._thread)
        slot(worker)
        self._thread.start()

    def stop(self) -> None:
        if self._thread is None:
            return
        if hasattr(self._worker, "cancel"):
            self._worker.cancel()
        self._thread.quit()
        self._thread.wait(3000)
        self._thread = None
        self._worker = None
