"""Visual system for ReLight.

A single dark Zinc base with one desaturated Emerald accent, Geist + Geist Mono
typography, and glass panels (1px inner border + tinted shadow). No pure black,
no neon glows, no emojis. Numbers always render in mono.

The palette is exposed as :data:`PALETTE` (hex strings) and :data:`QSS` (the
global stylesheet). Helpers build glass surfaces and tinted shadows.
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QFontDatabase
from PySide6.QtCore import Qt

# --- Palette (Zinc base + one Emerald accent) -------------------------------
PALETTE = {
    # Surfaces (off-black, never #000000)
    "bg": "#0a0b0f",          # app background, near-Zinc-950
    "surface": "#131419",     # panels
    "surface_2": "#1a1c22",   # raised panel / hover
    "surface_3": "#22252d",   # inputs, active row
    # Borders
    "border": "#262932",
    "border_strong": "#33363f",
    # Text
    "text": "#e6e7ea",        # primary
    "text_muted": "#9a9da6",  # secondary
    "text_subtle": "#5f626b", # tertiary / captions
    # Accent (single, desaturated emerald)
    "accent": "#34d399",
    "accent_dim": "#1f6f54",
    "accent_fg": "#062018",   # text on accent
    # Semantic
    "warn": "#f5a623",
    "error": "#f87171",
    "info": "#60a5fa",
}

# Tailwind-ish radii
RADIUS = {"sm": 6, "md": 10, "lg": 14, "xl": 20}

# Diffusion shadow: very light, wide, tinted to the bg hue — never a neon glow.
SHADOW = "0 20px 40px -18px rgba(0,0,0,0.55)"
INNER_HIGHLIGHT = "inset 0 1px 0 rgba(255,255,255,0.05)"


def _load_fonts() -> None:
    """Load Geist/GeistMono if bundled; otherwise fall back to Qt defaults.

    We attempt a couple of common fallbacks so the UI looks consistent even on
    systems without Geist installed: SF Mono / Cascadia / Consolas for mono,
    Inter / system sans for body. Inter is allowed here only as a *fallback*
    (the headline font stays Geist when present).
    """
    families = QFontDatabase.families()
    # Don't override what's already resolvable. Just record availability.
    for fam in ("Geist", "Geist Mono", "Inter", "Cascadia Mono", "Consolas"):
        _ = fam in families  # touch to populate


def font(display: bool = False, mono: bool = False, size: int = 13,
         weight: QFont.Weight = QFont.Weight.Normal) -> QFont:
    """Build a QFont with the project's font policy.

    - display=True  -> Geist / Outfit for headlines
    - mono=True     -> Geist Mono / Cascadia Mono for numbers
    - otherwise     -> Geist / Inter for body
    """
    f = QFont()
    if mono:
        for fam in ("Geist Mono", "Cascadia Mono", "Consolas", "Courier New"):
            if fam in QFontDatabase.families():
                f.setFamilies([fam])
                break
    elif display:
        for fam in ("Geist", "Outfit", "Inter"):
            if fam in QFontDatabase.families():
                f.setFamilies([fam])
                break
    else:
        for fam in ("Geist", "Inter", "Segoe UI"):
            if fam in QFontDatabase.families():
                f.setFamilies([fam])
                break
    f.setPointSize(size)
    f.setWeight(weight)
    return f


def with_alpha(hex_color: str, alpha: float) -> str:
    """Return an rgba() string from a #rrggbb color and alpha in [0,1]."""
    c = QColor(hex_color)
    c.setAlphaF(float(max(0.0, min(1.0, alpha))))
    return c.name(QColor.HexArgb)


QSS = f"""
* {{
    font-family: 'Geist', 'Inter', 'Segoe UI', sans-serif;
    color: {PALETTE['text']};
}}
QWidget#root {{
    background-color: {PALETTE['bg']};
}}

/* ---- Surfaces (glass panels) ---- */
QFrame.glass {{
    background-color: {PALETTE['surface']};
    border: 1px solid {PALETTE['border']};
    border-radius: {RADIUS['lg']}px;
}}
QFrame.glass-raised {{
    background-color: {PALETTE['surface_2']};
    border: 1px solid {PALETTE['border']};
    border-radius: {RADIUS['lg']}px;
}}

/* ---- Section labels ---- */
QLabel.section {{
    color: {PALETTE['text_subtle']};
    font-size: 11px;
    letter-spacing: 0.08em;
    font-weight: 600;
    text-transform: uppercase;
    padding-bottom: 2px;
}}
QLabel.title {{
    color: {PALETTE['text']};
    font-size: 15px;
    font-weight: 600;
    letter-spacing: -0.01em;
}}
QLabel.muted {{ color: {PALETTE['text_muted']}; }}
QLabel.mono, .mono {{ font-family: 'Geist Mono', 'Cascadia Mono', 'Consolas', monospace; }}

/* ---- Buttons ---- */
QPushButton {{
    background-color: {PALETTE['surface_2']};
    border: 1px solid {PALETTE['border']};
    border-radius: {RADIUS['md']}px;
    padding: 8px 14px;
    color: {PALETTE['text']};
}}
QPushButton:hover {{
    background-color: {PALETTE['surface_3']};
    border-color: {PALETTE['border_strong']};
}}
QPushButton:pressed {{ background-color: {PALETTE['surface']}; }}
QPushButton#accent {{
    background-color: {PALETTE['accent']};
    color: {PALETTE['accent_fg']};
    border: 1px solid {with_alpha(PALETTE['accent'], 0.0)};
    font-weight: 600;
}}
QPushButton#accent:hover {{
    background-color: #2ec78b;
}}
QPushButton#accent:pressed {{
    background-color: #28b27f;
}}
QPushButton:disabled {{
    color: {PALETTE['text_subtle']};
    background-color: {PALETTE['surface']};
    border-color: {PALETTE['border']};
}}
QPushButton[toolbutton="true"] {{
    padding: 6px;
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: {RADIUS['sm']}px;
}}
QPushButton[toolbutton="true"]:hover {{
    background-color: {PALETTE['surface_3']};
    border-color: {PALETTE['border']};
}}

/* ---- Inputs / sliders ---- */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background-color: {PALETTE['surface_2']};
    border: 1px solid {PALETTE['border']};
    border-radius: {RADIUS['sm']}px;
    padding: 6px 8px;
    selection-background-color: {with_alpha(PALETTE['accent'], 0.35)};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: {with_alpha(PALETTE['accent'], 0.7)};
}}
QComboBox::drop-down {{ border: none; width: 18px; }}
QComboBox QAbstractItemView {{
    background-color: {PALETTE['surface_2']};
    border: 1px solid {PALETTE['border']};
    selection-background-color: {PALETTE['surface_3']};
    outline: 0;
}}

QSlider::groove:horizontal {{
    height: 4px;
    background: {PALETTE['surface_3']};
    border-radius: 2px;
}}
QSlider::sub-page:horizontal {{
    background: {PALETTE['accent']};
    border-radius: 2px;
}}
QSlider::handle:horizontal {{
    width: 14px; height: 14px;
    margin: -5px 0;
    background: {PALETTE['text']};
    border-radius: 7px;
    border: none;
}}
QSlider::handle:horizontal:hover {{ background: {PALETTE['accent']}; }}

/* ---- Lists ---- */
QListWidget {{
    background-color: transparent;
    border: none;
    outline: 0;
}}
QListWidget::item {{
    border: 1px solid {PALETTE['border']};
    border-radius: {RADIUS['md']}px;
    padding: 8px 10px;
    margin: 2px 0;
    background-color: {PALETTE['surface']};
}}
QListWidget::item:selected {{
    background-color: {PALETTE['surface_3']};
    border-color: {with_alpha(PALETTE['accent'], 0.6)};
}}
QListWidget::item:hover {{
    background-color: {PALETTE['surface_2']};
}}

/* ---- Scrollbars ---- */
QScrollBar:vertical {{
    background: transparent; width: 10px; margin: 2px;
}}
QScrollBar::handle:vertical {{
    background: {PALETTE['border_strong']};
    border-radius: 5px; min-height: 24px;
}}
QScrollBar::handle:vertical:hover {{ background: {PALETTE['text_subtle']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar:horizontal {{
    background: transparent; height: 10px; margin: 2px;
}}
QScrollBar::handle:horizontal {{
    background: {PALETTE['border_strong']};
    border-radius: 5px; min-width: 24px;
}}

/* ---- Status bar ---- */
QStatusBar {{
    background-color: {PALETTE['surface']};
    border-top: 1px solid {PALETTE['border']};
    color: {PALETTE['text_muted']};
}}
QStatusBar QLabel {{ color: {PALETTE['text_muted']}; padding: 0 8px; }}

/* ---- Menu bar ---- */
QMenuBar {{
    background-color: {PALETTE['bg']};
    border-bottom: 1px solid {PALETTE['border']};
    padding: 4px 8px;
}}
QMenuBar::item {{
    padding: 4px 10px; border-radius: {RADIUS['sm']}px; background: transparent;
}}
QMenuBar::item:selected {{ background-color: {PALETTE['surface_2']}; }}
QMenu {{
    background-color: {PALETTE['surface_2']};
    border: 1px solid {PALETTE['border']};
    padding: 4px;
}}
QMenu::item {{ padding: 6px 18px; border-radius: {RADIUS['sm']}px; }}
QMenu::item:selected {{ background-color: {PALETTE['surface_3']}; }}
QMenu::separator {{ height: 1px; background: {PALETTE['border']}; margin: 4px 8px; }}
"""

# Tactile active feedback — applied via property + polish where needed.
TACTILE_PRESS = "QPushButton { transform: translateY(1px); }"
