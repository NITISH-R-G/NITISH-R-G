"""SVG assembly helpers.

Colour comes from two values only, ink and page (#FFFFFF and #000000). Every drawing therefore stays monochrome and
reads on both of GitHub's themes, and hierarchy comes from opacity alone.
"""

from __future__ import annotations

from html import escape

MODES = ("light", "dark")
INK = {"dark": "#FFFFFF", "light": "#000000"}
PAGE = {"dark": "#000000", "light": "#FFFFFF"}


def fmt(value: float, nd: int = 2) -> str:
    """Compact decimal text: no trailing zeros and no negative zero, so output is stable across platforms."""
    text = "%.*f" % (nd, value)
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in ("-0", "", "-"):
        return "0"
    return text


def num(value: float) -> str:
    return fmt(value, 2)


def _attrs(*parts: str) -> str:
    return " ".join(part for part in parts if part)


def _opacity(name: str, value: float) -> str:
    return "" if value >= 1 else '%s="%s"' % (name, num(value))


def _cls(name) -> str:
    return 'class="%s"' % name if name else ""


def _style(value) -> str:
    return 'style="%s"' % value if value else ""


def rect(x, y, width, height, *, rx=0.0, fill="none", fill_opacity=1.0, stroke=None, stroke_opacity=1.0,
         stroke_width=1.0, cls=None, style=None, opacity=1.0) -> str:
    return "<rect %s/>" % _attrs(
        'x="%s" y="%s" width="%s" height="%s"' % (num(x), num(y), num(width), num(height)),
        'rx="%s"' % num(rx) if rx else "",
        _cls(cls),
        _style(style),
        _opacity("opacity", opacity),
        'fill="%s"' % fill,
        _opacity("fill-opacity", fill_opacity) if fill != "none" else "",
        'stroke="%s"' % stroke if stroke else "",
        _opacity("stroke-opacity", stroke_opacity) if stroke else "",
        'stroke-width="%s"' % num(stroke_width) if stroke else "",
    )


def circle(cx, cy, r, *, fill="none", fill_opacity=1.0, stroke=None, stroke_opacity=1.0, stroke_width=1.0,
           cls=None, style=None, opacity=1.0) -> str:
    return "<circle %s/>" % _attrs(
        'cx="%s" cy="%s" r="%s"' % (num(cx), num(cy), num(r)),
        _cls(cls),
        _style(style),
        _opacity("opacity", opacity),
        'fill="%s"' % fill,
        _opacity("fill-opacity", fill_opacity) if fill != "none" else "",
        'stroke="%s"' % stroke if stroke else "",
        _opacity("stroke-opacity", stroke_opacity) if stroke else "",
        'stroke-width="%s"' % num(stroke_width) if stroke else "",
    )


def path(d: str, fill: str, opacity: float = 1.0, *, cls=None) -> str:
    if not d:
        return ""
    return "<path %s/>" % _attrs('d="%s"' % d, 'fill="%s"' % fill, _opacity("fill-opacity", opacity), _cls(cls))


def stroke_path(d: str, colour: str, opacity: float = 1.0, width: float = 1.5, *, cls=None, path_length=False,
                style=None) -> str:
    return "<path %s/>" % _attrs(
        'd="%s"' % d,
        'fill="none"',
        'stroke="%s"' % colour,
        _opacity("stroke-opacity", opacity),
        'stroke-width="%s"' % num(width),
        'pathLength="1"' if path_length else "",
        _cls(cls),
        _style(style),
    )


def motion(css: str) -> str:
    """Wraps animation rules so they run only for readers who have not asked for reduced motion."""
    return "@media (prefers-reduced-motion: no-preference){%s}" % css


def document(width: int, height: int, body: str, *, title: str, desc: str, css: str = "", defs=None) -> str:
    """A complete SVG document with a title, a description and role="img", so screen readers get the content.

    ``defs`` holds glyph outlines by key. Each is declared once and referenced with <use>, which keeps files small.
    """
    style = "<style>%s</style>" % css if css else ""
    defs_xml = ""
    if defs:
        items = "".join('<path id="%s" d="%s"/>' % (key, defs[key]) for key in sorted(defs))
        defs_xml = "<defs>%s</defs>" % items
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" role="img" '
        'aria-labelledby="t d"><title id="t">%s</title><desc id="d">%s</desc>%s%s%s</svg>\n'
        % (width, height, width, height, escape(title), escape(desc), style, defs_xml, body)
    )
