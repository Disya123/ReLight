"""Estimator registry / bootstrap wiring (no real models loaded)."""

from relight.core import bootstrap
from relight.core.estimator import build_chain, list_estimators


def test_bootstrap_registers_models():
    bootstrap.bootstrap()
    depth = list_estimators("depth")
    normals = list_estimators("normals")
    assert {s.name for s in depth} == {"depthpro", "midas-dpt"}
    assert {s.name for s in normals} == {"dsine"}
    assert any(s.is_default for s in depth)  # depthpro is default
    assert any(s.is_default for s in normals)


def test_build_chain_returns_requested_first():
    bootstrap.bootstrap()
    chain = build_chain("depth", "midas-dpt")
    assert chain[0].name == "midas-dpt"


def test_build_chain_unknown_falls_back_to_default():
    bootstrap.bootstrap()
    chain = build_chain("depth", "does-not-exist")
    assert chain  # still returns the default chain
    assert chain[0].name == "depthpro"
