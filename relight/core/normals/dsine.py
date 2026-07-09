"""DSINE normal estimator (default).

DSINE (Depth-aware Spatially-adaptive In-the-wild Neural normal Estimator) is
loaded via torch.hub from ``b1lnk/DSINE`` (the official hub entry). If torch.hub
fails (offline / repo moved), :meth:`is_available` returns False.

Model output is (3,H,W) in world space with +Z toward the viewer.
"""

from __future__ import annotations

import numpy as np

from ..device import torch_device
from .base import NormalEstimator


class DSINEEstimator(NormalEstimator):
    name = "dsine"

    def __init__(self) -> None:
        self._model = None
        self._device = None

    def is_available(self) -> bool:
        try:
            self._ensure_loaded()
            return self._model is not None
        except Exception:
            return False

    def _ensure_loaded(self) -> None:
        if self._model is not None:
            return
        import torch  # noqa: F401

        device = torch_device()
        # Official DSINE hub entry. The repo's hubconf exposes dsine().
        self._model = torch.hub.load("b1lnk/DSINE", "dsine", trust_repo=True)
        self._model.to(device).eval()
        self._device = device

    def _run(self, rgb: np.ndarray) -> np.ndarray:
        import torch

        self._ensure_loaded()
        device = self._device or torch_device()
        # rgb: (H,W,3) float32 [0,1] -> (1,3,H,W) CHW
        t = torch.from_numpy(rgb).permute(2, 0, 1).unsqueeze(0).to(device)
        with torch.no_grad():
            out = self._model(t)
        # DSINE returns a tuple; first element is the normal map.
        n = out[0] if isinstance(out, (tuple, list)) else out
        n = n.squeeze(0).cpu().numpy().astype(np.float32)  # (3,H,W)
        return np.transpose(n, (1, 2, 0))
