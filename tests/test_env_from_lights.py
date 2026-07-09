import numpy as np

from relight.core.lights import Light, LightScene
from relight.render.iclight import env_from_lights


def test_env_from_lights_basic_shape():
    scene = LightScene(lights=[Light(type="ambient", intensity=0.3)])
    env = env_from_lights(scene)
    assert env.env.shape == (128, 256, 3)
    assert env.env.dtype == np.float32
    assert env.env.max() <= 1.0 and env.env.min() >= 0.0


def test_env_ambient_only_brightens_uniformly():
    scene = LightScene(lights=[Light(type="ambient", color=(1, 1, 1), intensity=0.5)])
    env = env_from_lights(scene)
    assert np.allclose(env.env, env.env[0, 0])  # uniform


def test_env_directional_sets_dominant_direction():
    scene = LightScene(
        lights=[
            Light(type="directional", color=(1, 1, 1), intensity=1.0,
                  position=(1, -1, 0.5)),
        ]
    )
    env = env_from_lights(scene)
    n = np.linalg.norm(env.direction)
    assert abs(n - 1.0) < 1e-5
    # env has a bright lobe somewhere
    assert env.env.max() > 0.0


def test_env_custom_size():
    scene = LightScene(lights=[Light(type="ambient", intensity=1.0)])
    env = env_from_lights(scene, width=64, height=32)
    assert env.env.shape == (32, 64, 3)
