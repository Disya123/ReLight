"""Estimator protocol and plugin registry.

An :class:`Estimator` turns an RGB image into a single-channel (depth) or
three-channel (normals) ``float32`` ``np.ndarray``. Estimators register
themselves by name so the UI can present a model selector; the registry also
keeps a *fallback chain* so an unavailable model degrades gracefully.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Protocol, runtime_checkable

import numpy as np


@runtime_checkable
class Estimator(Protocol):
    name: str

    def is_available(self) -> bool:
        """Return True if the model's weights and deps are loadable right now."""
        ...

    def estimate(self, rgb: np.ndarray) -> np.ndarray:
        """Run inference on an RGB float32 image in [0,1], shape (H,W,3).

        Depth estimators return (H,W) float32 (larger = farther, by convention).
        Normal estimators return (H,W,3) float32 in [-1,1], world space with
        +Z toward the viewer.
        """
        ...


@dataclass
class EstimatorSpec:
    name: str
    kind: str  # "depth" | "normals"
    factory: Callable[[], Estimator]
    is_default: bool = False


_REGISTRY: dict[tuple[str, str], EstimatorSpec] = {}


def register(spec: EstimatorSpec) -> None:
    _REGISTRY[(spec.kind, spec.name)] = spec


def list_estimators(kind: str) -> list[EstimatorSpec]:
    return [s for (k, _), s in _REGISTRY.items() if k == kind]


def get_default(kind: str) -> EstimatorSpec | None:
    defaults = [s for s in list_estimators(kind) if s.is_default]
    if defaults:
        return defaults[0]
    specs = list_estimators(kind)
    return specs[0] if specs else None


def resolve(kind: str, name: str | None) -> EstimatorSpec | None:
    """Resolve by name, falling back to the default of the same kind."""
    if name:
        spec = _REGISTRY.get((kind, name))
        if spec is not None:
            return spec
    return get_default(kind)


def build_chain(kind: str, name: str | None) -> list[Estimator]:
    """Build an ordered list of estimators to try: requested, then fallbacks.

    Each estimator is instantiated lazily; callers should iterate and use the
    first one whose :meth:`is_available` returns True.
    """
    specs = list_estimators(kind)
    if not specs:
        return []
    requested = resolve(kind, name)
    ordered: list[EstimatorSpec] = []
    if requested is not None:
        ordered.append(requested)
    for s in specs:
        if s is not requested:
            ordered.append(s)
    estimators: list[Estimator] = []
    for s in ordered:
        try:
            estimators.append(s.factory())
        except Exception:
            continue
    return estimators
