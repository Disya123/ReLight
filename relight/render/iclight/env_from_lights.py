"""Convert a :class:`LightScene` into an IC-Light environment description.

IC-Light relights an image from a *background environment*. We synthesize that
environment from the user's light scene so the HQ render matches the live
preview's intent:

* directional lights contribute a directional gradient (azimuth/elevation +
  color).
* point lights are approximated as a localized Gaussian "spot" on the
  background sphere.
* ambient lights set a constant hemisphere floor.

The description is data (not a prompt): ``EnvDescription`` carries a 1x256
equirectangular RGB "environment" image plus a dominant direction. The IC-Light
renderer uses it as the conditioning background.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from ...core.lights import Light, LightScene


@dataclass
class EnvDescription:
    """Equirectangular background env plus dominant-light direction.

    ``env`` is float32 RGB in [0,1], shape (H=128, W=256, 3). ``direction`` is a
    unit vector pointing *toward* the dominant light (in a right-handed space
    with +Y up), used for shadow direction hints.
    """

    env: np.ndarray
    direction: tuple[float, float, float]
    intensity: float = 1.0


def _spherical_to_uv(direction: np.ndarray, width: int, height: int) -> tuple[int, int]:
    """Map a direction (x,y,z), +Y up, +Z forward, to equirect (u,v) pixels."""
    x, y, z = direction
    az = math.atan2(x, -z)  # azimuth around Y, 0 = -Z (behind viewer)
    el = math.asin(max(-1.0, min(1.0, y)))
    u = int((az / (2.0 * math.pi) + 0.5) * width) % width
    v = int((0.5 - el / math.pi) * height)
    return u, v


def env_from_lights(scene: LightScene, width: int = 256, height: int = 128) -> EnvDescription:
    """Build an equirect RGB environment from the light scene.

    Larger total intensity means a brighter environment; color is the weighted
    sum of all lights. The *dominant* (highest intensity * lamp weight)
    directional/point light defines ``direction``.
    """
    env = np.zeros((height, width, 3), dtype=np.float32)
    total_intensity = 0.0
    best_dir = np.array([0.0, 1.0, 0.0], dtype=np.float32)
    best_weight = -1.0

    for light in scene.lights:
        col = np.asarray(light.color, dtype=np.float32)
        i = float(light.intensity)
        total_intensity += i
        if light.type == "ambient":
            env += col[None, None, :] * i * 0.2
            continue

        # direction *toward* the light source (matches the relight convention):
        # for directional lights, position IS that direction; for point lights
        # it's the vector from the scene center to the light position.
        if light.type == "directional":
            d = np.asarray(light.position, dtype=np.float32)
        else:  # point: direction from scene center (0.5,0.5,0) to light pos
            pos = np.asarray(light.position, dtype=np.float32)
            d = np.array([pos[0] - 0.5, pos[1] - 0.5, pos[2]], dtype=np.float32)
        n = float(np.linalg.norm(d)) or 1.0
        d = d / n

        weight = i
        if weight > best_weight:
            best_weight = weight
            best_dir = d

        # deposit a Gaussian lobe on the env at the light's direction.
        u, v = _spherical_to_uv(d, width, height)
        _add_gaussian_lobe(env, u, v, col * i, radius=18 if light.type == "point" else 10)

    env = np.clip(env, 0.0, 1.0)
    n = float(np.linalg.norm(best_dir)) or 1.0
    dir_t = tuple(float(x) for x in (best_dir / n))
    return EnvDescription(env=env, direction=dir_t, intensity=float(total_intensity))


def _add_gaussian_lobe(
    env: np.ndarray, cu: int, cv: int, color: np.ndarray, radius: float
) -> None:
    """Stamp a Gaussian lobe centered at (cu,cv) on a wrap-around equirect env."""
    h, w, _ = env.shape
    ys = np.arange(h, dtype=np.float32)
    dy2 = (ys - cv) ** 2
    # sample a window in u to keep it cheap; wrap horizontally.
    span = int(radius * 3)
    for du in range(-span, span + 1):
        u = (cu + du) % w
        dx2 = float(du * du)
        falloff = np.exp(-(dx2 + dy2) / (2.0 * radius * radius))
        env[:, u, :] += color[None, :] * falloff[:, None]
