"""Light scene model.

A :class:`LightScene` is an ordered collection of :class:`Light` objects plus a
serializer to/from plain dicts (JSON-safe). The scene is the single source of
truth shared between the GL preview, the IC-Light env generator, and the project
file format.
"""

from __future__ import annotations

import copy
from dataclasses import asdict, dataclass, field
from typing import Any, Iterator, Literal

LightType = Literal["point", "directional", "ambient"]


@dataclass
class Light:
    """A single light source.

    ``position`` is in *normalized canvas space*: x,y in [0,1] (0,0 = top-left of
    the image), z >= 0 with larger z meaning "closer to the viewer". For
    directional lights only the *direction* (from position toward the image
    plane at z=0) matters, so a convenient choice is position = light direction
    vector scaled onto the unit cube.

    ``radius`` is the soft-radius for point lights (in normalized image units);
    ignored by directional/ambient.
    """

    type: LightType = "point"
    color: tuple[float, float, float] = (1.0, 1.0, 1.0)
    intensity: float = 1.0
    radius: float = 0.05
    position: tuple[float, float, float] = (0.5, 0.5, 1.0)
    name: str = ""

    def __post_init__(self) -> None:
        # Coerce sequences to tuples for hashability / consistency.
        self.color = tuple(float(c) for c in self.color)
        self.position = tuple(float(p) for p in self.position)
        if self.type not in ("point", "directional", "ambient"):
            raise ValueError(f"unknown light type: {self.type!r}")
        if self.intensity < 0:
            raise ValueError("intensity must be >= 0")
        if self.radius < 0:
            raise ValueError("radius must be >= 0")
        if not self.name:
            self.name = self.type.capitalize()

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["color"] = list(self.color)
        d["position"] = list(self.position)
        return d

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Light":
        return cls(
            type=d["type"],
            color=tuple(d.get("color", (1.0, 1.0, 1.0))),
            intensity=float(d.get("intensity", 1.0)),
            radius=float(d.get("radius", 0.05)),
            position=tuple(d.get("position", (0.5, 0.5, 1.0))),
            name=str(d.get("name", "")),
        )

    def direction_to_pixel(self, px: float, py: float) -> tuple[float, float, float]:
        """Unit direction from this light toward pixel (px, py) in canvas space.

        For directional lights the position *is* the direction (light is at
        infinity), so we return the negated/normalized position; for point lights
        we compute the vector from the light position to the pixel.
        """
        if self.type == "directional":
            x, y, z = self.position
            # position is the direction *toward* the light; surface->light L is
            # the normalized position (light is at infinity in that direction).
            n = (x * x + y * y + z * z) ** 0.5 or 1.0
            return (x / n, y / n, z / n)
        if self.type == "ambient":
            return (0.0, 0.0, 0.0)
        # point
        dx = px - self.position[0]
        dy = py - self.position[1]
        dz = -self.position[2]
        n = (dx * dx + dy * dy + dz * dz) ** 0.5 or 1.0
        return (dx / n, dy / n, dz / n)


@dataclass
class LightScene:
    lights: list[Light] = field(default_factory=list)

    def __iter__(self) -> Iterator[Light]:
        return iter(self.lights)

    def __len__(self) -> int:
        return len(self.lights)

    def __getitem__(self, idx: int) -> Light:
        return self.lights[idx]

    def add(self, light: Light) -> None:
        self.lights.append(light)

    def remove(self, idx: int) -> Light:
        return self.lights.pop(idx)

    def replace(self, idx: int, light: Light) -> None:
        self.lights[idx] = light

    def ambient_terms(self) -> list[Light]:
        return [l for l in self.lights if l.type == "ambient"]

    def dynamic_terms(self) -> list[Light]:
        return [l for l in self.lights if l.type != "ambient"]

    def clone(self) -> "LightScene":
        return LightScene(lights=[copy.deepcopy(l) for l in self.lights])

    def to_dict(self) -> dict[str, Any]:
        return {"version": 1, "lights": [l.to_dict() for l in self.lights]}

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "LightScene":
        version = d.get("version", 1)
        if version != 1:
            raise ValueError(f"unsupported LightScene version: {version}")
        return cls(lights=[Light.from_dict(item) for item in d.get("lights", [])])
