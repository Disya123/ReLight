"""Minimal inline SVG icon set (no emojis, no external deps).

Each icon is a 24x24 stroke icon rendered as a QPixmap / QIcon on demand. We
keep a tiny custom set to avoid pulling a Qt icon dependency; strokes use a
1.6px width and currentColor semantics (caller picks the color).

Usage:
    icon = make_icon("sun", color=PALETTE["text"], size=18)
    button.setIcon(icon)
"""

from __future__ import annotations

from PySide6.QtCore import QByteArray, QSize, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

# 24x24 stroke glyphs. Stroke is applied via the SVG's stroke attribute; we
# inject the caller's color by string formatting.
_ICONS: dict[str, str] = {
    "sun": (
        '<path d="M12 3v2 M12 19v2 M5 5l1.4 1.4 M17.6 17.6L19 19 M3 12h2 M19 12h2 '
        'M5 19l1.4-1.4 M17.6 6.4L19 5" />'
        '<circle cx="12" cy="12" r="4" />'
    ),
    "point": '<circle cx="12" cy="12" r="3" /><path d="M12 2v3 M12 19v3 M2 12h3 M19 12h3" />',
    "directional": '<path d="M4 4l16 16" /><path d="M16 4l-2 2 4 4 2-2z" opacity="0.0"/><path d="M4 4l3 0 0 -3" opacity="0"/><circle cx="5" cy="5" r="1.6" fill="currentColor" stroke="none"/><path d="M7 7l9 9" />',
    "ambient": '<circle cx="12" cy="12" r="9" /><path d="M12 7v10 M7 12h10" opacity="0.4"/>',
    "plus": '<path d="M12 5v14 M5 12h14" />',
    "trash": '<path d="M4 7h16 M9 7V5h6v2 M6 7l1 13h10l1-13" />',
    "export": '<path d="M12 4v12 M8 8l4-4 4 4 M5 20h14" />',
    "image": '<rect x="3" y="4" width="18" height="16" rx="2" /><circle cx="9" cy="10" r="2" /><path d="M21 16l-5-5-7 7" />',
    "layers": '<path d="M12 3l9 5-9 5-9-5 9-5z" /><path d="M3 13l9 5 9-5" />',
    "play": '<path d="M7 4l13 8-13 8V4z" fill="currentColor" stroke="none" />',
    "sparkle": '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z" />',
    "refresh": '<path d="M4 12a8 8 0 1 1 2.3 5.6 M4 20v-5h5" />',
    "settings": (
        '<circle cx="12" cy="12" r="3" />'
        '<path d="M12 2v3 M12 19v3 M2 12h3 M19 12h3 M5 5l2 2 M17 17l2 2 '
        'M5 19l2-2 M17 7l2-2" />'
    ),
    "check": '<path d="M5 12l5 5L20 7" />',
    "warning": '<path d="M12 3l9 16H3l9-16z" /><path d="M12 10v4 M12 17h.01" />',
    "info": '<circle cx="12" cy="12" r="9" /><path d="M12 11v5 M12 8h.01" />',
    "device": '<rect x="3" y="4" width="18" height="12" rx="2" /><path d="M8 20h8 M12 16v4" />',
    "drag": '<path d="M9 5v14 M15 5v14 M5 9h14 M5 15h14" opacity="0.5"/>',
    "fit": '<path d="M4 9V4h5 M20 9V4h-5 M4 15v5h5 M20 15v5h-5" />',
    "zoom": '<circle cx="11" cy="11" r="6" /><path d="M21 21l-5-5" />',
}

_STROKE_TEMPLATE = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" '
    'viewBox="0 0 24 24" fill="none" '
    'stroke="{color}" stroke-width="{width}" stroke-linecap="round" '
    'stroke-linejoin="round">{body}</svg>'
)


def make_icon(name: str, *, color: str = "#e6e7ea", size: int = 18,
              stroke_width: float = 1.6) -> QIcon:
    """Render an SVG icon as a QIcon at the requested size/color."""
    body = _ICONS.get(name)
    if body is None:
        body = _ICONS["info"]
    svg = _STROKE_TEMPLATE.format(color=color, width=stroke_width, body=body)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    if not renderer.isValid():
        return QIcon()
    pm = QPixmap(QSize(size, size))
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    renderer.render(p)
    p.end()
    return QIcon(pm)


def make_pixmap(name: str, *, color: str = "#e6e7ea", size: int = 18,
                stroke_width: float = 1.6) -> QPixmap:
    """Same as :func:`make_icon` but returns the underlying QPixmap."""
    body = _ICONS.get(name)
    if body is None:
        body = _ICONS["info"]
    svg = _STROKE_TEMPLATE.format(color=color, width=stroke_width, body=body)
    renderer = QSvgRenderer(QByteArray(svg.encode("utf-8")))
    pm = QPixmap(QSize(size, size))
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    renderer.render(p)
    p.end()
    return pm
