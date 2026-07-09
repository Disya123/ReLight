# ReLight

Relight ordinary photographs from estimated normal and depth maps.

The application estimates a depth map (DepthPro / MiDaS fallback) and a normal
map (DSINE) from a single RGB image, then provides an interactive OpenGL preview
with draggable light sources and a high-quality neural relight pass (IC-Light).

See `docs/superpowers/specs/2026-07-09-relight-design.md` for the design.

## Status

Core, IO, ICLight model and GL shaders are implemented. The PySide6 UI is not yet
written.

## Install

```bash
pip install -e ".[torch,ui,dev]"
# then a torch build matching your platform, e.g.:
pip install torch --index-url https://download.pytorch.org/whl/cu121
```

## Run (once UI exists)

```bash
relight
```
