"""Upload numpy arrays as GL textures for the relight shader."""

from __future__ import annotations

import numpy as np
from OpenGL import GL


def _target_for(channels: int) -> int:
    return GL.GL_RGB32F if channels == 3 else GL.GL_R32F


def _format_for(channels: int) -> int:
    return GL.GL_RGB if channels == 3 else GL.GL_RED


def _dtype_for(arr: np.ndarray) -> int:
    if arr.dtype == np.float32:
        return GL.GL_FLOAT
    return GL.GL_UNSIGNED_BYTE


def create_texture(arr: np.ndarray) -> int:
    """Allocate and upload a 2D texture. Returns the texture id.

    The array is converted to float32 (contiguous) and uploaded as either
    R32F (single channel) or RGB32F (three channels).
    """
    arr = np.ascontiguousarray(arr, dtype=np.float32)
    tex = GL.glGenTextures(1)
    GL.glBindTexture(GL.GL_TEXTURE_2D, tex)
    if arr.ndim == 2:
        h, w = arr.shape
        channels = 1
        arr3 = arr.reshape(h, w, 1)
    elif arr.ndim == 3 and arr.shape[2] in (1, 3):
        h, w, channels = arr.shape
        if channels == 1:
            arr3 = arr.reshape(h, w, 1)
        else:
            arr3 = arr
    else:
        raise ValueError(f"unsupported texture shape: {arr.shape}")

    GL.glTexImage2D(
        GL.GL_TEXTURE_2D, 0, _target_for(channels),
        w, h, 0, _format_for(channels), GL.GL_FLOAT, arr3.tobytes(),
    )
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MIN_FILTER, GL.GL_LINEAR)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_MAG_FILTER, GL.GL_LINEAR)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_S, GL.GL_CLAMP_TO_EDGE)
    GL.glTexParameteri(GL.GL_TEXTURE_2D, GL.GL_TEXTURE_WRAP_T, GL.GL_CLAMP_TO_EDGE)
    GL.glBindTexture(GL.GL_TEXTURE_2D, 0)
    return tex


def delete_texture(tex: int) -> None:
    GL.glDeleteTextures([tex])


def _read_shader_source(name: str) -> str:
    from pathlib import Path
    here = Path(__file__).parent / "shaders" / name
    return here.read_text(encoding="utf-8")


VERTEX_SOURCE = lambda: _read_shader_source("relight.vert")  # noqa: E731
FRAGMENT_SOURCE = lambda: _read_shader_source("relight.frag")  # noqa: E731
