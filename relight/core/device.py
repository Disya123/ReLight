"""Auto-detect the best available torch device.

Preference order: CUDA > CPU. MPS is accepted if present and torch supports it,
but is not actively validated in v1.
"""

from __future__ import annotations

from functools import lru_cache


@lru_cache(maxsize=1)
def detect_device() -> str:
    """Return the best available device string for torch.

    Returns ``"cuda"``, ``"mps"`` or ``"cpu"``. The choice is cached for the
    process lifetime; tests can call :func:`reset_device_cache` to re-detect.
    """
    try:
        import torch
    except Exception:  # torch not installed -> no neural models available
        return "cpu"

    try:
        if torch.cuda.is_available():
            return "cuda"
    except Exception:
        pass

    try:
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return "mps"
    except Exception:
        pass

    return "cpu"


def reset_device_cache() -> None:
    detect_device.cache_clear()


def torch_device() -> "torch.device":  # type: ignore[name-defined]
    """Return a ``torch.device`` for the detected device string."""
    import torch

    return torch.device(detect_device())


def device_label() -> str:
    """Human-friendly label for the status bar (e.g. ``"CUDA"``)."""
    return detect_device().upper()
