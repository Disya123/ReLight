"""QOpenGLWidget that runs the relight fragment shader in real time.

The widget holds the GL program + textures for albedo/normal/depth. On each
paint it uploads the current light scene as uniforms and draws a full-screen
triangle. Mouse events drive light dragging (the canvas wrapper translates
screen coords -> canvas UV before forwarding).
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import numpy as np
from OpenGL import GL

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from ...core.lights import LightScene
from . import textures


SHADER_DIR = Path(__file__).parent / "shaders"

# Mirrors MAX_LIGHTS in the fragment shader.
MAX_LIGHTS = 16


def _compile(shader_type: int, source: str) -> int:
    sid = GL.glCreateShader(shader_type)
    src = source.encode("utf-8")
    GL.glShaderSource(sid, [src])
    GL.glCompileShader(sid)
    status = GL.glGetShaderiv(sid, GL.GL_COMPILE_STATUS)
    if status != GL.GL_TRUE:
        log = GL.glGetShaderInfoLog(sid).decode("utf-8", "replace")
        GL.glDeleteShader(sid)
        raise RuntimeError(f"shader compile failed:\n{log}")
    return sid


def _link(vsrc: str, fsrc: str) -> int:
    prog = GL.glCreateProgram()
    v = _compile(GL.GL_VERTEX_SHADER, vsrc)
    f = _compile(GL.GL_FRAGMENT_SHADER, fsrc)
    GL.glAttachShader(prog, v)
    GL.glAttachShader(prog, f)
    GL.glLinkProgram(prog)
    if GL.glGetProgramiv(prog, GL.GL_LINK_STATUS) != GL.GL_TRUE:
        log = GL.glGetProgramInfoLog(prog).decode("utf-8", "replace")
        raise RuntimeError(f"program link failed:\n{log}")
    GL.glDeleteShader(v)
    GL.glDeleteShader(f)
    return prog


class GLRelightWidget(QOpenGLWidget):
    """Real-time relight preview.

    Emits :attr:`ready` once the GL program is linked and a frame has been
    rendered. :meth:`set_maps` uploads textures; :meth:`set_scene` updates
    uniforms without rebuilding.
    """

    ready = Signal()

    # Light type codes matching the shader.
    _T_POINT = 0.0
    _T_DIR = 1.0
    _T_AMBIENT = 2.0

    def __init__(self, parent=None) -> None:
        fmt = QSurfaceFormat()
        fmt.setVersion(3, 3)
        fmt.setProfile(QSurfaceFormat.CoreProfile)
        fmt.setSamples(4)
        QSurfaceFormat.setDefaultFormat(fmt)
        super().__init__(parent)
        self.setObjectName("glcanvas")
        self._program: Optional[int] = None
        self._tex: dict[str, int] = {}
        self._vao: Optional[int] = None
        self._scene: Optional[LightScene] = None
        self._ambient_color = (1.0, 1.0, 1.0)
        self._ambient_intensity = 0.0
        self._specular = 0.15
        self._shadow_samples = 6
        self._dirty = True
        self._gl_ok = False

    # --- lifecycle ---------------------------------------------------------
    def initializeGL(self) -> None:
        try:
            vsrc = (SHADER_DIR / "relight.vert").read_text(encoding="utf-8")
            fsrc = (SHADER_DIR / "relight.frag").read_text(encoding="utf-8")
            self._program = _link(vsrc, fsrc)
            # An empty VAO is enough for gl_VertexID-driven full-screen triangle.
            self._vao = GL.glGenVertexArrays(1)
            self._gl_ok = True
            self.ready.emit()
        except Exception as e:  # pragma: no cover - depends on GL driver
            self._gl_ok = False
            self._error = str(e)
            print(f"[GL] init failed: {e}")
        self._dirty = True

    def resizeGL(self, w: int, h: int) -> None:
        GL.glViewport(0, 0, max(1, w), max(1, h))

    def paintGL(self) -> None:
        if not self._gl_ok or self._program is None:
            GL.glClearColor(0.04, 0.04, 0.06, 1.0)
            GL.glClear(GL.GL_COLOR_BUFFER_BIT)
            return
        GL.glClearColor(0.04, 0.04, 0.06, 1.0)
        GL.glClear(GL.GL_COLOR_BUFFER_BIT)
        GL.glUseProgram(self._program)
        self._bind_textures()
        self._upload_uniforms()
        GL.glBindVertexArray(self._vao)
        GL.glDrawArrays(GL.GL_TRIANGLES, 0, 3)
        GL.glBindVertexArray(0)
        GL.glUseProgram(0)

    # --- public API --------------------------------------------------------
    def is_ok(self) -> bool:
        return self._gl_ok

    def set_maps(self, albedo: np.ndarray, normals: np.ndarray,
                 depth: np.ndarray) -> None:
        """(Re)upload the three textures. Called when a new image/maps arrive."""
        for t in self._tex.values():
            try:
                textures.delete_texture(t)
            except Exception:
                pass
        self._tex = {
            "albedo": textures.create_texture(albedo),
            "normal": textures.create_texture((normals + 1.0) * 0.5),  # [0,1] for sampler
            "depth": textures.create_texture(depth),
        }
        self._dirty = True
        self.update()

    def set_scene(self, scene: LightScene) -> None:
        self._scene = scene
        self.update()

    def set_ambient(self, color, intensity: float) -> None:
        self._ambient_color = tuple(float(c) for c in color)
        self._ambient_intensity = float(intensity)
        self.update()

    def set_specular(self, strength: float) -> None:
        self._specular = float(strength)
        self.update()

    def set_shadow_samples(self, n: int) -> None:
        self._shadow_samples = int(max(0, min(32, n)))
        self.update()

    def release_textures(self) -> None:
        for t in self._tex.values():
            try:
                textures.delete_texture(t)
            except Exception:
                pass
        self._tex = {}

    # --- uniform upload ----------------------------------------------------
    def _bind_textures(self) -> None:
        units = {"albedo": 0, "normal": 1, "depth": 2}
        for name, unit in units.items():
            loc = GL.glGetUniformLocation(self._program, f"u{name.capitalize()}")
            if loc < 0:
                continue
            tex = self._tex.get(name)
            GL.glActiveTexture(GL.GL_TEXTURE0 + unit)
            GL.glBindTexture(GL.GL_TEXTURE_2D, tex if tex is not None else 0)
            GL.glUniform1i(loc, unit)

    def _upload_uniforms(self) -> None:
        p = self._program
        # Ambient (folded into the shader's ambient term).
        loc = GL.glGetUniformLocation(p, "uAmbientColor")
        if loc >= 0:
            GL.glUniform3f(loc, *self._ambient_color)
        loc = GL.glGetUniformLocation(p, "uAmbientIntensity")
        if loc >= 0:
            GL.glUniform1f(loc, self._ambient_intensity)
        loc = GL.glGetUniformLocation(p, "uSpecularStrength")
        if loc >= 0:
            GL.glUniform1f(loc, self._specular)
        loc = GL.glGetUniformLocation(p, "uViewZ")
        if loc >= 0:
            GL.glUniform1f(loc, 1.0)
        loc = GL.glGetUniformLocation(p, "uShadowSamples")
        if loc >= 0:
            GL.glUniform1i(loc, int(self._shadow_samples))

        scene = self._scene
        n = 0
        lights_pos = []
        colors = []
        intensities = []
        radii = []
        if scene is not None:
            for light in scene.dynamic_terms()[:MAX_LIGHTS]:
                if light.type == "point":
                    t = self._T_POINT
                elif light.type == "directional":
                    t = self._T_DIR
                else:
                    continue
                lights_pos.append((light.position[0], light.position[1],
                                   light.position[2], t))
                colors.append(tuple(light.color))
                intensities.append(light.intensity)
                radii.append(light.radius)
                n += 1
            # Ambient is summed separately in the shader; if the scene has no
            # ambient light, fold the configured ambient term in.

        loc = GL.glGetUniformLocation(p, "uNumLights")
        if loc >= 0:
            GL.glUniform1i(loc, n)
        if n:
            loc = GL.glGetUniformLocation(p, "uLights[0]")
            if loc >= 0:
                flat = []
                for lp in lights_pos:
                    flat.extend(lp)
                GL.glUniform4fv(loc, n, np.asarray(flat, dtype=np.float32))
            loc = GL.glGetUniformLocation(p, "uLightColor[0]")
            if loc >= 0:
                flat = []
                for c in colors:
                    flat.extend(c)
                GL.glUniform3fv(loc, n, np.asarray(flat, dtype=np.float32))
            loc = GL.glGetUniformLocation(p, "uLightIntensity[0]")
            if loc >= 0:
                GL.glUniform1fv(loc, n, np.asarray(intensities, dtype=np.float32))
            loc = GL.glGetUniformLocation(p, "uLightRadius[0]")
            if loc >= 0:
                GL.glUniform1fv(loc, n, np.asarray(radii, dtype=np.float32))
