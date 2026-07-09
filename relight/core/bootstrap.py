"""Register bundled estimators with the plugin registry.

Call :func:`bootstrap` once at app start so the UI's model selector can enumerate
models. Importing this module does NOT load torch or any weights — that only
happens lazily inside each estimator's ``_ensure_loaded``.
"""

from __future__ import annotations

from .estimator import EstimatorSpec, register, list_estimators

_BOOTSTRAPPED = False


def bootstrap() -> None:
    global _BOOTSTRAPPED
    if _BOOTSTRAPPED:
        return
    _BOOTSTRAPPED = True

    from .depth.depthpro import DepthProEstimator
    from .depth.midas import MiDaSDPTEstimator
    from .normals.dsine import DSINEEstimator

    register(
        EstimatorSpec(
            name="depthpro",
            kind="depth",
            factory=DepthProEstimator,
            is_default=True,
        )
    )
    register(
        EstimatorSpec(
            name="midas-dpt",
            kind="depth",
            factory=MiDaSDPTEstimator,
            is_default=False,
        )
    )
    register(
        EstimatorSpec(
            name="dsine",
            kind="normals",
            factory=DSINEEstimator,
            is_default=True,
        )
    )


def available_names(kind: str) -> list[str]:
    bootstrap()
    return [s.name for s in list_estimators(kind)]
