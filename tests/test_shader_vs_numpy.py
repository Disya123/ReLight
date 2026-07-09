import numpy as np

from relight.core.lights import Light, LightScene
from relight.render.gl.numpy_reference import render_lambertian


def _flat_normals(h, w, nvec=(0, 0, 1)):
    n = np.array(nvec, dtype=np.float32)
    n = n / np.linalg.norm(n)
    return np.tile(n, (h, w, 1))


def test_lambertian_frontal_normal_full_bright():
    h = w = 32
    albedo = np.ones((h, w, 3), dtype=np.float32) * 0.5
    normals = _flat_normals(h, w, (0, 0, 1))
    scene = LightScene(
        lights=[
            Light(type="directional", color=(1, 1, 1), intensity=1.0,
                  position=(0.0, 0.0, 1.0)),
        ]
    )
    lit = render_lambertian(albedo, normals, scene)
    # N·L = 1 for frontal normal and light straight at viewer -> albedo
    assert np.allclose(lit, 0.5, atol=1e-4)


def test_lambertian_side_light_dimmer():
    h = w = 16
    albedo = np.ones((h, w, 3), dtype=np.float32) * 0.5
    normals = _flat_normals(h, w, (0, 0, 1))
    # Light from +x (position is direction toward light). L=(1,0,0). N·L = 0.
    scene = LightScene(
        lights=[Light(type="directional", color=(1, 1, 1), intensity=1.0,
                      position=(1.0, 0.0, 0.0))]
    )
    lit = render_lambertian(albedo, normals, scene)
    # Specular also vanishes (H·N=0). Lit should be ~0.
    assert lit.max() < 1e-3


def test_ambient_adds_uniform():
    h = w = 16
    albedo = np.ones((h, w, 3), dtype=np.float32) * 0.5
    normals = _flat_normals(h, w, (0, 0, 1))
    scene = LightScene(lights=[Light(type="ambient", color=(1, 1, 1), intensity=0.4)])
    lit = render_lambertian(albedo, normals, scene, ambient_intensity=0.0)
    assert np.allclose(lit, 0.2, atol=1e-4)  # 0.5 * 0.4


def test_clip_to_unit_range():
    h = w = 8
    albedo = np.ones((h, w, 3), dtype=np.float32)
    normals = _flat_normals(h, w, (0, 0, 1))
    scene = LightScene(
        lights=[
            Light(type="directional", intensity=5.0, position=(0.0, 0.0, 1.0)),
            Light(type="ambient", intensity=2.0),
        ]
    )
    lit = render_lambertian(albedo, normals, scene)
    assert lit.min() >= 0.0 and lit.max() <= 1.0
