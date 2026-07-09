from relight.core.lights import Light, LightScene


def test_light_validates_type():
    import pytest

    with pytest.raises(ValueError):
        Light(type="bogus")
    with pytest.raises(ValueError):
        Light(intensity=-0.1)
    with pytest.raises(ValueError):
        Light(radius=-1.0)


def test_scene_roundtrip():
    scene = LightScene(
        lights=[
            Light(type="point", color=(0.9, 0.1, 0.1), intensity=2.0,
                  radius=0.1, position=(0.2, 0.3, 0.5), name="key"),
            Light(type="directional", color=(1, 1, 1), intensity=1.0,
                  position=(1, -1, 0.5), name="sun"),
            Light(type="ambient", intensity=0.3),
        ]
    )
    d = scene.to_dict()
    back = LightScene.from_dict(d)
    assert len(back) == 3
    assert back[0].name == "key"
    assert back[0].color == (0.9, 0.1, 0.1)
    assert back[1].type == "directional"
    assert back[2].type == "ambient"
    assert back[2].intensity == 0.3


def test_scene_clone_is_deep():
    scene = LightScene(lights=[Light(name="a")])
    clone = scene.clone()
    clone.lights[0].name = "b"
    assert scene.lights[0].name == "a"


def test_dynamic_and_ambient_split():
    scene = LightScene(
        lights=[
            Light(type="ambient", intensity=0.3),
            Light(type="point", intensity=1.0),
            Light(type="directional", intensity=2.0),
        ]
    )
    assert len(scene.dynamic_terms()) == 2
    assert len(scene.ambient_terms()) == 1
