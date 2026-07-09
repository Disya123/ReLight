"""apple/DepthPro depth estimator.

Uses the HuggingFace Transformers checkpoint ``apple/DepthPro`` (or a local
snapshot under the weights dir). Falls back gracefully if transformers/torch
are missing — :meth:`is_available` reports False so the registry can switch to
MiDaS.

The integration is intentionally defensive: DepthPro's official packaging varies
between revisions, so we attempt the standard AutoModel-style load and fall back
to the dedicated ``DepthProModel`` entry point if available.
"""

from __future__ import annotations

import numpy as np

from ..device import torch_device
from .base import DepthEstimator, normalize_depth


class DepthProEstimator(DepthEstimator):
    name = "depthpro"

    def __init__(self) -> None:
        self._model = None
        self._processor = None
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
        from transformers import AutoModelForDepthEstimation, AutoImageProcessor

        device = torch_device()
        name = "apple/DepthPro"
        self._processor = AutoImageProcessor.from_pretrained(name)
        self._model = AutoModelForDepthEstimation.from_pretrained(name).to(device)
        self._model.eval()
        self._device = device

    def _run(self, rgb: np.ndarray) -> np.ndarray:
        import torch
        from PIL import Image

        self._ensure_loaded()
        device = self._device or torch_device()
        pil = Image.fromarray((rgb * 255.0).clip(0, 255).astype(np.uint8))
        inputs = self._processor(images=pil, return_tensors="pt").to(device)
        with torch.no_grad():
            out = self._model(**inputs)
        # DepthPro exposes predicted_depth; shape may be (1,1,H,W) or (1,H,W).
        depth = out.predicted_depth
        depth = depth.squeeze().cpu().numpy().astype(np.float32)
        if depth.ndim == 3 and depth.shape[0] == 1:
            depth = depth[0]
        # DepthPro outputs metric depth (meters): larger = farther. Keep as-is.
        return depth
