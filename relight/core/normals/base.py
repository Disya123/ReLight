"""Shared helpers for normal estimators."""

from __future__ import annotations

import numpy as np


class NormalEstimator:
    """Base class. Concrete estimators implement :meth:`_run` and set ``name``."""

    name = "normals-base"

    def estimate(self, rgb: np.ndarray) -> np.ndarray:
        rgb = np.asarray(rgb, dtype=np.float32)
        if rgb.ndim != 3 or rgb.shape[2] != 3:
            raise ValueError(f"expected (H,W,3) RGB, got {rgb.shape}")
        if rgb.max() > 1.5:
            rgb = rgb.astype(np.float32) / 255.0
        normals = self._run(rgb)
        return normalize_normals(normals)

    def _run(self, rgb: np.ndarray) -> np.ndarray:  # pragma: no cover - abstract
        raise NotImplementedError

    def is_available(self) -> bool:  # pragma: no cover - abstract
        raise NotImplementedError


def normalize_normals(n: np.ndarray) -> np.ndarray:
    """Ensure shape (H,W,3), unit length, +Z toward viewer."""
    n = np.asarray(n, dtype=np.float32)
    if n.ndim == 3 and n.shape[0] == 3 and n.shape[-1] != 3:
        n = np.transpose(n, (1, 2, 0))
    if n.shape[-1] != 3:
        raise ValueError(f"normal map must have 3 channels, got {n.shape}")
    # Re-orthogonalize per-pixel and renormalize; flips so +Z is toward viewer.
    norm = np.linalg.norm(n, axis=-1, keepdims=True)
    norm = np.where(norm < 1e-8, 1.0, norm)
    n = n / norm
    if n[..., 2].mean() < 0:
        n = -n
    return n.astype(np.float32)
