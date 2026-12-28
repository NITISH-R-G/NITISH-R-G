"""SVG helpers for the profile visuals.

Every glyph is an outline taken from the supplied Montserrat Italic files (lib/typeset.py), so
no output depends on an installed or fetched font. Colour is ink only: #FFFFFF on the dark
variant and #000000 on the light variant. Hierarchy comes from opacity, never from other hues.
"""

from __future__ import annotations

from functools import lru_cache
from html import escape

from lib.typeset import Face

WEIGHT_FACE = {
    "black": "black-italic",
    "semibold": "semibold-italic",
    "medium": "medium-italic",
    "regular": "italic",
    "light": "light-italic",
}


@lru_cache(maxsize=None)
def face(weight: str) -> Face:
    if weight not in WEIGHT_FACE:
        raise KeyError(f"unknown weight {weight!r}; expected one of {sorted(WEIGHT_FACE)}")
    return Face(WEIGHT_FACE[weight])


def ink(mode: str) -> str:
    if mode == "dark":
        return "#FFFFFF"
    if mode == "light":
        return "#000000"
    raise ValueError(f"mode must be 'dark' or 'light', not {mode!r}")


def num(value: float) -> str:
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text


def measure(value: str, size: float, weight: str = "regular") -> float:
    return face(weight).svg_paths(value, size, 0, 0)[1]


def wrap(value: str, width: float, size: float, weight: str = "regular", max_lines: int = 2) -> list[str]:
    """Greedy word wrap measured with the real font. Fails loudly instead of overflowing."""
    lines: list[str] = []
    current = ""
    for word in value.split():
        candidate = f"{current} {word}".strip()
        if current and measure(candidate, size, weight) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    if len(lines) > max_lines:
        raise ValueError(f"needs {len(lines)} lines, at most {max_lines} allowed: {value!r}")
    return lines


def text(value: str, x: float, y: float, size: float, *, mode: str, weight: str = "regular",
         anchor: str = "start", opacity: float = 1.0) -> str:
    items, _ = face(weight).svg_paths(value, size, x, y, anchor=anchor)
    data = " ".join(item["d"] for item in items)
    if not data:
        return ""
    alpha = "" if opacity >= 1 else f' fill-opacity="{num(opacity)}"'
    return f'<path d="{data}" fill="{ink(mode)}"{alpha}/>'


def lines(values: list[str], x: float, y: float, size: float, step: float, *, mode: str,
          weight: str = "regular", anchor: str = "start", opacity: float = 1.0) -> str:
    return "".join(
        text(value, x, y + index * step, size, mode=mode, weight=weight, anchor=anchor, opacity=opacity)
        for index, value in enumerate(values)
    )


def motion(css: str) -> str:
    """Wrap animation rules so they only run for readers who have not asked for reduced motion."""
    return "@media (prefers-reduced-motion: no-preference){" + css + "}"


def document(width: int, height: int, body: str, *, title: str, desc: str, css: str = "") -> str:
    style = f"<style>{css}</style>" if css else ""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="t d">'
        f'<title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc>'
        f"{style}{body}</svg>\n"
    )
