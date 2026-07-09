"""Image loading, normalization and export.

* :func:`load_rgb` reads PNG/JPG and returns a float32 RGB array in [0,1] plus
  the original (H,W) size.
* :func:`save_rgb` writes a [0,1] RGB array back to PNG/JPG.
* :func:`save_depth16` writes a 16-bit PNG depth map (handy for export).
* :func:`save_normals` writes an RGB visualization of a normal map.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image


def load_rgb(path: str | Path) -> tuple[np.ndarray, tuple[int, int]]:
    """Load an image as float32 RGB in [0,1]. Returns (array, (H,W))."""
    img = Image.open(path).convert("RGB")
    arr = np.asarray(img, dtype=np.float32) / 255.0
    return arr, (int(arr.shape[0]), int(arr.shape[1]))


def to_uint8(rgb: np.ndarray) -> np.ndarray:
    arr = np.clip(np.asarray(rgb, dtype=np.float32), 0.0, 1.0)
    return (arr * 255.0 + 0.5).astype(np.uint8)


def save_rgb(path: str | Path, rgb: np.ndarray) -> None:
    """Save an RGB [0,1] array as PNG or JPG (inferred from extension)."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(to_uint8(rgb), mode="RGB").save(p)


def save_depth16(path: str | Path, depth: np.ndarray) -> None:
    """Save a depth map (float, larger=farther) as a 16-bit grayscale PNG."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    d = np.clip(np.asarray(depth, dtype=np.float32), 0.0, 1.0)
    u16 = (d * 65535.0 + 0.5).astype(np.uint16)
    # Pillow deprecates passing mode to change dtype; write via I;16 View field.
    Image.fromarray(u16).save(p, format="PNG", bits=16)


def save_normals(path: str | Path, normals: np.ndarray) -> None:
    """Save a normal map as an RGB PNG (xyz -> rgb, range [-1,1] -> [0,1])."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    n = np.asarray(normals, dtype=np.float32)
    vis = (n + 1.0) * 0.5
    Image.fromarray(to_uint8(vis), mode="RGB").save(p)


def resize_long_edge(rgb: np.ndarray, long_edge: int) -> np.ndarray:
    """Resize so the long side is <= ``long_edge``, keeping aspect ratio."""
    h, w = rgb.shape[:2]
    m = max(h, w)
    if m <= long_edge:
        return rgb
    scale = long_edge / m
    nw, nh = max(1, int(round(w * scale))), max(1, int(round(h * scale)))
    img = Image.fromarray(to_uint8(rgb), mode="RGB").resize(
        (nw, nh), Image.LANCZOS
    )
    return np.asarray(img, dtype=np.float32) / 255.0
