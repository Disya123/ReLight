"""``.relight`` project files.

A project bundles the source image reference, the chosen estimator names and the
light scene. It is a JSON sidecar (image bytes stay external). Loading a project
re-reads the image and re-derives maps (or pulls them from cache).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..core.lights import LightScene


def save_project(path: str | Path, *, image_path: str, depth_model: str,
                 normals_model: str, scene: LightScene) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    blob: dict[str, Any] = {
        "version": 1,
        "image": str(Path(image_path).resolve()),
        "depth_model": depth_model,
        "normals_model": normals_model,
        "scene": scene.to_dict(),
    }
    p.write_text(json.dumps(blob, indent=2), encoding="utf-8")


def load_project(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    blob = json.loads(p.read_text(encoding="utf-8"))
    if blob.get("version") != 1:
        raise ValueError(f"unsupported project version: {blob.get('version')}")
    blob["scene"] = LightScene.from_dict(blob["scene"])
    return blob
