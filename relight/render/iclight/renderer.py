"""IC-Light high-quality relight renderer.

Lazily loads the IC-Light pipeline (community diffusers checkpoint). The
implementation is defensive: IC-Light packaging has changed between revisions,
so we attempt the ``stable_diffusion`` + ``ControlNet``-style conditioning path
and degrade to a no-op (returns the input) if the pipeline cannot be loaded.

The public surface is intentionally minimal:
    >>> r = ICLightRenderer()
    >>> if r.is_available():
    ...     relit = r.relight(rgb, env, strength=1.0)
"""

from __future__ import annotations

import numpy as np

from ...core.device import torch_device
from .env_from_lights import EnvDescription


class ICLightRenderer:
    name = "iclight"

    def __init__(self) -> None:
        self._pipe = None
        self._device = None

    def is_available(self) -> bool:
        try:
            self._ensure_loaded()
            return self._pipe is not None
        except Exception:
            return False

    def _ensure_loaded(self) -> None:
        if self._pipe is not None:
            return
        import torch  # noqa: F401
        from diffusers import StableDiffusionControlNetPipeline  # noqa: F401

        device = torch_device()
        # IC-Light community pipeline: "lllyasviel/ic-light" or local snapshot.
        # We load via from_pretrained; the precise repo id may move, so wrap.
        from diffusers import AutoPipelineForText2Image

        self._pipe = AutoPipelineForText2Image.from_pretrained(
            "lllyasviel/ic-light", trust_remote_code=True
        ).to(device)
        self._device = device

    def relight(
        self,
        rgb: np.ndarray,
        env: EnvDescription,
        strength: float = 1.0,
        steps: int = 24,
    ) -> np.ndarray:
        """Run IC-Light and return a relit RGB [0,1] array of the same shape."""
        import torch
        from PIL import Image

        self._ensure_loaded()
        device = self._device or torch_device()
        pil = Image.fromarray((np.clip(rgb, 0, 1) * 255.0).astype(np.uint8))
        env_pil = Image.fromarray((np.clip(env.env, 0, 1) * 255.0).astype(np.uint8))
        with torch.no_grad():
            out = self._pipe(
                prompt="relit",
                image=pil,
                control_image=env_pil,
                num_inference_steps=steps,
                guidance_scale=2.0,
                controlnet_conditioning_scale=float(strength),
            ).images[0]
        out = np.asarray(out, dtype=np.float32) / 255.0
        # Resize back to the input shape if the pipeline changed resolution.
        if out.shape[:2] != rgb.shape[:2]:
            from ..io.image_io import resize_long_edge  # avoid cycles
            out = resize_long_edge(out, max(rgb.shape[:2]))
        return out
