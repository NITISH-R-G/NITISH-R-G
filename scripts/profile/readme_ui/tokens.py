"""Design tokens and theme presets.

The palette is two values, ink and page: #FFFFFF and #000000. Hierarchy comes from opacity, never from another colour,
so each drawing reads the same on GitHub's light and dark themes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .errors import ReadmeUIError
from .fonts import FontFace

BUNDLED_FONT_DIR = Path(__file__).resolve().parent / "fonts" / "montserrat"
LICENCE_FILE = "OFL.txt"
# weight -> (file name, glyph key prefix). The prefix keeps glyph references unique when two faces share a document.
FACES = {
    "black": ("Montserrat-BlackItalic.ttf", "bk"),
    "semibold": ("Montserrat-SemiBoldItalic.ttf", "sb"),
    "medium": ("Montserrat-MediumItalic.ttf", "md"),
    "regular": ("Montserrat-Italic.ttf", "rg"),
    "light": ("Montserrat-LightItalic.ttf", "lt"),
}


@dataclass(frozen=True)
class TypeRole:
    """A named text style. Sizes are for the 360 px design width. On a 375 px phone with 16 px page padding GitHub shows
    that column at about 343 px, a scale of 0.95, so the smallest role stays near 12 px."""

    size: float
    weight: str
    line_height: float
    tone: str


TYPE_ROLES = {
    "display": TypeRole(40, "black", 1.08, "text"),
    "metric": TypeRole(34, "black", 1.05, "text"),
    "title": TypeRole(24, "semibold", 1.2, "text"),
    "heading": TypeRole(18, "semibold", 1.3, "text"),
    "lead": TypeRole(19, "medium", 1.4, "secondary"),
    "body": TypeRole(15.5, "regular", 1.45, "secondary"),
    "small": TypeRole(14, "regular", 1.4, "secondary"),
    "label": TypeRole(13, "medium", 1.3, "muted"),
    "button": TypeRole(15, "semibold", 1.0, "text"),
    "chip": TypeRole(13, "medium", 1.0, "secondary"),
}

# Ink opacity by tone. The contrast preset raises every step for readers who need more separation.
# Only text, secondary and muted may carry information: each must reach CONTRAST_FLOOR on the page (see tone_contrast).
# faint is decoration only.
OPACITY = {
    "monochrome": {"text": 1.0, "secondary": 0.78, "muted": 0.62, "faint": 0.42,
                   "line": 0.3, "hairline": 0.14, "surface": 0.08},
    "monochrome-contrast": {"text": 1.0, "secondary": 0.9, "muted": 0.78, "faint": 0.55,
                            "line": 0.5, "hairline": 0.26, "surface": 0.12},
}
PRESETS = tuple(OPACITY)
INFORMATIONAL_TONES = ("text", "secondary", "muted")
CONTRAST_FLOOR = 4.5  # WCAG 2.2 AA for normal text

_HEX = {"dark": (0xFF, 0xFF, 0xFF), "light": (0x00, 0x00, 0x00)}  # ink per mode
_PAGE = {"dark": (0x00, 0x00, 0x00), "light": (0xFF, 0xFF, 0xFF)}


def _luminance(rgb) -> float:
    def channel(value: float) -> float:
        value /= 255.0
        return value / 12.92 if value <= 0.03928 else ((value + 0.055) / 1.055) ** 2.4

    red, green, blue = (channel(v) for v in rgb)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(first, second) -> float:
    """WCAG contrast ratio between two RGB triples."""
    lighter, darker = sorted((_luminance(first), _luminance(second)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


def tone_contrast(preset: str, tone: str, mode: str) -> float:
    """Contrast of text drawn at one tone: ink at that opacity over the page, for one colour mode."""
    if preset not in OPACITY:
        raise ValueError("unknown theme %r" % preset)
    alpha = OPACITY[preset][tone]
    page = _PAGE[mode]
    ink = _HEX[mode]
    blended = tuple(p + (i - p) * alpha for p, i in zip(page, ink))
    return contrast_ratio(blended, page)


@dataclass
class Theme:
    name: str
    faces: dict
    opacity: dict
    canvas_width: int = 360
    roles: dict = field(default_factory=lambda: dict(TYPE_ROLES))

    def face(self, weight: str) -> FontFace:
        if weight not in self.faces:
            raise ReadmeUIError("theme %r has no face for weight %r" % (self.name, weight))
        return self.faces[weight]

    def attribution(self) -> str:
        info = self.faces["regular"].info
        return "Typography: %s (Italic), %s licence, outlined to SVG paths." % (info.family, info.licence)


@lru_cache(maxsize=8)
def _faces(font_dir: str, pins: tuple) -> dict:
    directory = Path(font_dir)
    licence = directory / LICENCE_FILE
    pin_map = dict(pins)
    return {weight: FontFace(directory / name, prefix=prefix, licence_file=licence, sha256=pin_map.get(name))
            for weight, (name, prefix) in FACES.items()}


def load_theme(preset: str = "monochrome", *, font_dir=None, sha256=None) -> Theme:
    """Loads a preset with its font files. Every face is licence-checked, and pinned hashes are verified."""
    if preset not in OPACITY:
        raise ReadmeUIError("unknown theme %r; choose one of %s" % (preset, ", ".join(PRESETS)))
    directory = str(Path(font_dir) if font_dir is not None else BUNDLED_FONT_DIR)
    pins = tuple(sorted((sha256 or {}).items()))
    return Theme(name=preset, faces=dict(_faces(directory, pins)), opacity=dict(OPACITY[preset]))
