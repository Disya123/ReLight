"""GL preview renderer (PySide6 QOpenGLWidget) + numpy reference fallback."""
from .numpy_reference import render_lambertian

__all__ = ["render_lambertian"]
# relight_widget and textures are imported lazily by the UI (requires QtOpenGL).
