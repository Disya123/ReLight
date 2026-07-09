"""Shared helpers for depth estimators.

A depth estimator produces a (H,W) float32 array. ReLight treats depth as
*relative*: larger value = farther from the camera. Some models emit inverse
depth (MiDaS) which must be inverted here.
"""

from __future__ import annotations

import numpy as np


class DepthEstimator:
    """Base class providing image preparation. Concrete estimators implement
    :meth:`_run` (model forward) and set ``self.name``."""

    name = "depth-base"

    def estimate(self, rgb: np.ndarray) -> np.ndarray:
        rgb = np.asarray(rgb, dtype=np.float32)
        if rgb.ndim != 3 or rgb.shape[2] != 3:
            raise ValueError(f"expected (H,W,3) RGB, got {rgb.shape}")
        if rgb.max() > 1.5:  # crude sRGB detection
            rgb = rgb.astype(np.float32) / 255.0
        depth = self._run(rgb)
        return normalize_depth(depth)

    def _run(self, rgb: np.ndarray) -> np.ndarray:  # pragma: no cover - abstract
        raise NotImplementedError

    def is_available(self) -> bool:  # pragma: no cover - abstract
        raise NotImplementedError


def normalize_depth(depth: np.ndarray) -> np.ndarray:
    """Scale a depth map to float32 in [0,1] preserving relative ordering."""
    depth = np.asarray(depth, dtype=np.float32)
    finite = depth[np.isfinite(depth)]
    if finite.size == 0:
        return np.zeros_like(depth)
    lo, hi = float(finite.min()), float(finite.max())
    if hi - lo < 1e-8:
        return np.zeros_like(depth)
    out = (depth - lo) / (hi - lo)
    out = np.nan_to_num(out, nan=0.0, posinf=1.0, neginf=0.0)
    return out.astype(np.float32)


def relative_to_metric_hint(depth: np.ndarray) -> np.ndarray:
    """Light heuristic mapping relative depth [0,1] to a quasi-metric range.

    Used by the soft-shadow raymarcher so that step sizes are reasonable
    regardless of the estimator's native scale. Output is in [0.1, 10] units
    of "image-width"; not true meters, but consistent.
    """
    d = np.clip(np.asarray(depth, dtype=np.float32), 0.0, 1.0)
    return 0.1 + d * 9.9
