"""On-disk cache for estimated depth/normal maps, keyed by image hash.

Storing the heavy numpy arrays avoids re-running neural estimators when the
user reopens an image or toggles between light scenes. Each entry is a pair of
files: ``<hash>.<kind>.npz`` (the array) and ``<hash>.<kind>.meta.json`` (the
estimator name, shape, dtype, timestamp).
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import numpy as np

from .. import config


def image_hash(rgb: np.ndarray) -> str:
    """Stable hash of an RGB image (content-addressed, not Python's hash)."""
    h = hashlib.blake2b(digest_size=20)
    h.update(rgb.tobytes())
    h.update(str(rgb.shape).encode())
    h.update(str(rgb.dtype).encode())
    return h.hexdigest()


def _path(hash_: str, kind: str) -> Path:
    return config.CACHE_DIR / f"{hash_}.{kind}.npz"


def _meta_path(hash_: str, kind: str) -> Path:
    return config.CACHE_DIR / f"{hash_}.{kind}.meta.json"


def get(hash_: str, kind: str, estimator_name: str) -> np.ndarray | None:
    """Return the cached array if it matches the requested estimator name."""
    meta_p = _meta_path(hash_, kind)
    arr_p = _path(hash_, kind)
    if not (meta_p.exists() and arr_p.exists()):
        return None
    try:
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
        if meta.get("estimator") != estimator_name:
            return None
        with np.load(arr_p) as data:
            return data["arr"]
    except Exception:
        # Corrupted cache entry — drop it so it recomputes.
        for p in (meta_p, arr_p):
            try:
                p.unlink()
            except Exception:
                pass
        return None


def put(hash_: str, kind: str, estimator_name: str, arr: np.ndarray) -> None:
    config.ensure_dirs()
    arr_p = _path(hash_, kind)
    np.savez_compressed(arr_p, arr=arr.astype(np.float32, copy=False))
    _meta_path(hash_, kind).write_text(
        json.dumps(
            {
                "estimator": estimator_name,
                "shape": list(arr.shape),
                "dtype": str(arr.dtype),
                "kind": kind,
                "ts": time.time(),
            }
        ),
        encoding="utf-8",
    )


def clear() -> None:
    """Wipe the whole cache directory."""
    d = config.CACHE_DIR
    if not d.exists():
        return
    for p in d.iterdir():
        try:
            p.unlink()
        except Exception:
            pass
