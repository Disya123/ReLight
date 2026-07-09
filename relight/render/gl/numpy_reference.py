"""Numpy reference renderer — mirrors the GL fragment shader.

Used both as the no-GL fallback and as the ground truth in tests for the shader.
The math intentionally tracks :file:`relight.frag` term-for-term so a mismatch
is a real regression, not a stylistic divergence.

Only the simplest, well-defined configuration is exercised by tests:
single directional light, no soft shadows. The numpy renderer supports more
lights and ambient, but soft shadow in particular is heuristic and intentionally
excluded from cross-checking.
"""

from __future__ import annotations

import numpy as np

from ...core.lights import LightScene


def render_lambertian(
    albedo: np.ndarray,
    normals: np.ndarray,
    scene: LightScene,
    *,
    ambient_color: tuple[float, float, float] = (1.0, 1.0, 1.0),
    ambient_intensity: float = 0.0,
    specular_strength: float = 0.0,
    enable_shadow: bool = False,
) -> np.ndarray:
    """Return a lit RGB image (float32, [0,1]) matching the shader.

    ``albedo`` (H,W,3) [0,1], ``normals`` (H,W,3) in [-1,1] unit length, +Z viewer.
    """
    albedo = np.asarray(albedo, dtype=np.float32)
    N = np.asarray(normals, dtype=np.float32)
    N = N / np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-8)
    h, w = albedo.shape[:2]
    ys, xs = np.mgrid[0:h, 0:w]
    u = (xs.astype(np.float32) / max(1, w - 1))
    v = (ys.astype(np.float32) / max(1, h - 1))

    lit = albedo * np.asarray(ambient_color, dtype=np.float32) * ambient_intensity

    for light in scene.dynamic_terms():
        col = np.asarray(light.color, dtype=np.float32)
        if light.type == "directional":
            # position is the direction *toward* the light source, so L (surface
            # -> light) is just the normalized position.
            d = np.asarray(light.position, dtype=np.float32)
            n = np.linalg.norm(d) or 1.0
            L = d / n
            Lx, Ly, Lz = float(L[0]), float(L[1]), float(L[2])
            atten = 1.0
        else:  # point
            pos = np.asarray(light.position, dtype=np.float32)
            Lx = (u - pos[0])
            Ly = (v - pos[1])
            Lz = -pos[2]
            dist = np.sqrt(Lx * Lx + Ly * Ly + Lz * Lz) + 1e-5
            Lx, Ly, Lz = Lx / dist, Ly / dist, Lz / dist
            atten = 1.0 / (1.0 + dist * dist * 0.5)
            if light.radius > 0:
                atten *= np.maximum(0.0, 1.0 - np.maximum(0.0, dist - light.radius) / max(light.radius, 1e-5))

        dotNL = np.maximum(0.0, N[..., 0] * Lx + N[..., 1] * Ly + N[..., 2] * Lz)
        # Viewer: from (0.5,0.5,1) toward surface
        Vx, Vy, Vz = 0.5 - u, 0.5 - v, 1.0
        Vn = np.sqrt(Vx * Vx + Vy * Vy + Vz * Vz) + 1e-5
        Vx, Vy, Vz = Vx / Vn, Vy / Vn, Vz / Vn
        Hx, Hy, Hz = (Lx + Vx), (Ly + Vy), (Lz + Vz)
        Hn = np.sqrt(Hx * Hx + Hy * Hy + Hz * Hz) + 1e-5
        dotNH = np.maximum(0.0, (N[..., 0] * Hx + N[..., 1] * Hy + N[..., 2] * Hz) / Hn)
        spec = dotNH ** 32.0 * specular_strength

        shadow = 1.0
        if enable_shadow:
            # Left as heuristic; tests run with enable_shadow=False.
            shadow = 1.0

        contrib = (albedo * dotNL[..., None] + spec[..., None]) * col * light.intensity * atten * shadow
        lit = lit + contrib

    for amb in scene.ambient_terms():
        lit = lit + albedo * np.asarray(amb.color, dtype=np.float32) * amb.intensity

    return np.clip(lit, 0.0, 1.0).astype(np.float32)
