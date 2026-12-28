"""Montserrat Italic outlines for every generated asset.

Shaping uses HarfBuzz (uharfbuzz) so kerning matches the font. Glyph outlines come from
fontTools. Nothing here falls back to another typeface: a face that is missing raises.

Two outputs:
  * SVG glyph paths (for animated SVG assets, badges and charts); text becomes shapes.
  * Flattened polygons (for ASCII STL extrusion); curves are sampled, then simplified.
"""

from __future__ import annotations

from pathlib import Path

import mapbox_earcut as earcut
import numpy as np
import uharfbuzz as hb
from fontTools.pens.basePen import BasePen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from shapely.geometry import Polygon
from shapely.ops import unary_union

REPO = Path(__file__).resolve().parents[3]
FONT_DIR = REPO / "fonts" / "montserrat"

FACES = {
    "black-italic": "Montserrat-BlackItalic.ttf",
    "semibold-italic": "Montserrat-SemiBoldItalic.ttf",
    "medium-italic": "Montserrat-MediumItalic.ttf",
    "italic": "Montserrat-Italic.ttf",
    "light-italic": "Montserrat-LightItalic.ttf",
}


def fmt(value: float, nd: int = 2) -> str:
    """Compact decimal text: no trailing zeros, no negative zero."""
    text = f"{value:.{nd}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in ("-0", ""):
        return "0"
    return text


class Face:
    """One Montserrat Italic file, with shaping and outline access."""

    def __init__(self, key: str):
        if key not in FACES:
            raise KeyError(f"unknown face {key!r}; expected one of {sorted(FACES)}")
        self.key = key
        self.path = FONT_DIR / FACES[key]
        if not self.path.exists():
            raise FileNotFoundError(f"missing font file: {self.path}")
        self.tt = TTFont(self.path)
        self.upem = self.tt["head"].unitsPerEm
        self.glyphset = self.tt.getGlyphSet()
        self.order = self.tt.getGlyphOrder()
        self.hb = hb.Font(hb.Face(hb.Blob.from_file_path(str(self.path))))

    def layout(self, text: str, tracking: float = 0.0):
        """Shape text. Returns ([(glyph_name, pen_x_em, cluster)], width_em).

        tracking is extra advance per glyph in em (0.0 keeps the font's spacing).
        """
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self.hb, buf, {"kern": True, "liga": False})
        glyphs = []
        x = 0.0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            name = self.order[info.codepoint]
            glyphs.append((name, (x + pos.x_offset) / self.upem, info.cluster))
            x += pos.x_advance + tracking * self.upem
        width = (x - tracking * self.upem) / self.upem if glyphs else 0.0
        return glyphs, width

    def svg_paths(self, text: str, size: float, x: float, y: float,
                  anchor: str = "start", tracking: float = 0.0):
        """Glyph outlines as SVG path data in pixel space (y grows downward).

        Returns (items, width_px) where items = [{"d", "cluster", "x"}]. Empty glyphs
        (spaces) are omitted from the output.
        """
        glyphs, width_em = self.layout(text, tracking)
        width = width_em * size
        origin = x - {"start": 0.0, "middle": width / 2, "end": width}[anchor]
        scale = size / self.upem
        items = []
        for name, pen_x, cluster in glyphs:
            glyph_x = origin + pen_x * size
            # One decimal (0.1 px) is below what a reader can see at 14 to 28 px, and it keeps the
            # outlined text, which is most of each SVG, small enough to load quickly in a README.
            pen = SVGPathPen(self.glyphset, ntos=lambda v: fmt(v, 1))
            self.glyphset[name].draw(TransformPen(pen, (scale, 0, 0, -scale, glyph_x, y)))
            d = pen.getCommands()
            if d:
                items.append({"d": d, "cluster": cluster, "x": round(glyph_x, 2)})
        return items, width

    def model_contours(self, text: str, size: float, steps: int = 3, tracking: float = 0.0):
        """Flattened glyph contours for STL work, in model units (y up, origin at pen start).

        Returns (glyph_geometries, width) where each geometry is a shapely (Multi)Polygon
        for one glyph, tagged with its cluster index, so callers can animate per letter.
        """
        glyphs, width_em = self.layout(text, tracking)
        scale = size / self.upem
        out = []
        for name, pen_x, cluster in glyphs:
            pen = _Flatten(self.glyphset, steps)
            self.glyphset[name].draw(TransformPen(pen, (scale, 0, 0, scale, pen_x * size, 0.0)))
            geom = contours_to_geometry(pen.contours)
            if geom is not None and not geom.is_empty:
                out.append((cluster, geom))
        return out, width_em * size


class _Flatten(BasePen):
    """Samples quadratic and cubic segments into straight polylines."""

    def __init__(self, glyphset, steps: int):
        super().__init__(glyphset)
        self.steps = max(1, steps)
        self.contours: list[list[tuple[float, float]]] = []
        self._cur: list[tuple[float, float]] = []

    def _moveTo(self, pt):
        self._flush()
        self._cur = [tuple(pt)]

    def _lineTo(self, pt):
        self._cur.append(tuple(pt))

    def _qCurveToOne(self, p1, p2):
        p0 = self._getCurrentPoint()
        for i in range(1, self.steps + 1):
            t = i / self.steps
            a, b, c = (1 - t) ** 2, 2 * (1 - t) * t, t * t
            self._cur.append((a * p0[0] + b * p1[0] + c * p2[0], a * p0[1] + b * p1[1] + c * p2[1]))

    def _curveToOne(self, p1, p2, p3):
        p0 = self._getCurrentPoint()
        for i in range(1, self.steps + 1):
            t = i / self.steps
            a, b = (1 - t) ** 3, 3 * (1 - t) ** 2 * t
            c, d = 3 * (1 - t) * t * t, t ** 3
            self._cur.append((
                a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
                a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1],
            ))

    def _closePath(self):
        self._flush()

    def _endPath(self):
        self._flush()

    def _flush(self):
        if len(self._cur) >= 3:
            self.contours.append(self._cur)
        self._cur = []


def signed_area(points) -> float:
    """Shoelace area: positive for counter-clockwise rings in y-up coordinates."""
    total = 0.0
    n = len(points)
    for i in range(n):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % n]
        total += x1 * y2 - x2 * y1
    return total / 2.0


def contours_to_geometry(contours):
    """Nonzero-style fill of TrueType contours: the largest contour fixes the outer winding,
    opposite-winding contours are holes."""
    if not contours:
        return None
    areas = [signed_area(c) for c in contours]
    largest = max(range(len(contours)), key=lambda i: abs(areas[i]))
    outer_sign = 1 if areas[largest] > 0 else -1
    outers, holes = [], []
    for contour, area in zip(contours, areas):
        poly = Polygon(contour).buffer(0)
        if poly.is_empty:
            continue
        (outers if (area > 0) == (outer_sign > 0) else holes).append(poly)
    if not outers:
        return None
    geom = unary_union(outers)
    if holes:
        geom = geom.difference(unary_union(holes))
    return geom


def triangulate(geom):
    """Ear-clip every polygon (with holes) via mapbox earcut. Returns 2D triangles."""
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    tris = []
    for poly in polys:
        if poly.is_empty:
            continue
        rings = [list(poly.exterior.coords)[:-1]] + [list(r.coords)[:-1] for r in poly.interiors]
        verts = np.array([p for ring in rings for p in ring], dtype=np.float64)
        ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
        idx = np.asarray(earcut.triangulate_float64(verts, ends)).reshape(-1, 3)
        for a, b, c in idx:
            tris.append((tuple(verts[a]), tuple(verts[b]), tuple(verts[c])))
    return tris


def _cross_z(a, b, c) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def extrude(geom, depth: float, z0: float = 0.0):
    """Closed solid from a 2D (Multi)Polygon: front cap at z0+depth, back cap at z0, walls between.

    Winding is set so every facet normal points out of the solid.
    """
    z1 = z0 + depth
    tris = []
    for a, b, c in triangulate(geom):
        ccw = _cross_z(a, b, c) > 0
        f = [(a[0], a[1], z1), (b[0], b[1], z1), (c[0], c[1], z1)]
        g = [(a[0], a[1], z0), (b[0], b[1], z0), (c[0], c[1], z0)]
        tris.append(tuple(f) if ccw else (f[0], f[2], f[1]))
        tris.append((g[0], g[2], g[1]) if ccw else tuple(g))
    polys = [geom] if geom.geom_type == "Polygon" else list(geom.geoms)
    for poly in polys:
        rings = [(list(poly.exterior.coords)[:-1], False)]
        rings += [(list(r.coords)[:-1], True) for r in poly.interiors]
        for pts, is_hole in rings:
            # Solid lies to the left of each edge: outer rings CCW, holes CW.
            if (signed_area(pts) > 0) == is_hole:
                pts = pts[::-1]
            n = len(pts)
            for i in range(n):
                ax, ay = pts[i]
                bx, by = pts[(i + 1) % n]
                a0, b0 = (ax, ay, z0), (bx, by, z0)
                a1, b1 = (ax, ay, z1), (bx, by, z1)
                tris.append((a0, b0, b1))
                tris.append((a0, b1, a1))
    return tris
