"""MiDaS DPT-Small depth estimator, used as a fallback.

MiDaS emits *inverse* depth (larger = nearer), so we invert before normalizing.
Loaded from ``Intel/dpt-hybrid-midas`` via transformers when available; if
transformers is missing but torch_hub is configured, we try torch.hub instead.
"""

from __future__ import annotations

import numpy as np

from ..device import torch_device
from .base import DepthEstimator


class MiDaSDPTEstimator(DepthEstimator):
    name = "midas-dpt"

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

        device = torch_device()
        try:
            from transformers import AutoModelForDepthEstimation, AutoImageProcessor

            name = "Intel/dpt-hybrid-midas"
            self._processor = AutoImageProcessor.from_pretrained(name)
            self._model = AutoModelForDepthEstimation.from_pretrained(name).to(device)
        except Exception:
            # torch.hub fallback (keeps MiDaS usable without transformers)
            self._model = torch.hub.load("intel-isl/MiDaS", "DPT_Hybrid")
            self._model.to(device).eval()
            self._processor = None
        self._device = device

    def _run(self, rgb: np.ndarray) -> np.ndarray:
        import torch
        from PIL import Image

        self._ensure_loaded()
        device = self._device or torch_device()
        pil = Image.fromarray((rgb * 255.0).clip(0, 255).astype(np.uint8)).convert("RGB")
        if self._processor is not None:
            inputs = self._processor(images=pil, return_tensors="pt").to(device)
            with torch.no_grad():
                out = self._model(**inputs)
            depth = out.predicted_depth.squeeze().cpu().numpy().astype(np.float32)
        else:
            import torchvision.transforms.functional as TF

            t = TF.to_tensor(pil).to(device)
            with torch.no_grad():
                out = self._model(t.unsqueeze(0))
            depth = out.squeeze().cpu().numpy().astype(np.float32)
        if depth.ndim == 3 and depth.shape[0] == 1:
            depth = depth[0]
        # MiDaS emits inverse depth (larger = nearer) -> invert to larger=farther.
        return -depth
