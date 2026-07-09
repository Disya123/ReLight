"""Application configuration: paths, defaults, preview limits."""

from __future__ import annotations

import os
from pathlib import Path

# Root for user data (weights cache, image cache, settings).
def _user_dir() -> Path:
    base = os.environ.get("RELIGHT_HOME")
    if base:
        return Path(base)
    return Path.home() / ".cache" / "relight"


USER_DIR: Path = _user_dir()
CACHE_DIR: Path = USER_DIR / "cache"
WEIGHTS_DIR: Path = USER_DIR / "weights"
SETTINGS_PATH: Path = USER_DIR / "settings.json"

# Maximum preview edge length (long side). Larger images are downscaled for the
# live GL preview; exports render at full resolution from the cached maps.
PREVIEW_MAX_EDGE: int = 2048

# Default light scene applied to a freshly opened image.
DEFAULT_LIGHTS = [
    {
        "type": "directional",
        "color": [1.0, 1.0, 1.0],
        "intensity": 1.0,
        "radius": 0.0,
        "position": [0.5, 0.5, 1.0],  # in normalized canvas space, z toward viewer
    },
    {
        "type": "ambient",
        "color": [1.0, 1.0, 1.0],
        "intensity": 0.25,
        "radius": 0.0,
        "position": [0.0, 0.0, 0.0],
    },
]


def ensure_dirs() -> None:
    """Create the user directories on demand (called lazily by IO/cache)."""
    for d in (CACHE_DIR, WEIGHTS_DIR):
        d.mkdir(parents=True, exist_ok=True)
