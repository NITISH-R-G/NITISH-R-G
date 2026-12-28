"""Native ASCII STL models for the profile README.

Only models that carry real information are built. build_models.py builds `skyline` alone: one
column per week of real GitHub contribution days. `text_extrusion` is defined here but not called;
scripts/profile/README.md lists it under unused code.

Output is deterministic. lib/stl.py quantises coordinates and reports exact facet counts and
byte sizes so the README stays far below GitHub's 512 KB Markdown render limit.
"""

from __future__ import annotations

import math

from shapely.affinity import affine_transform
from shapely.ops import unary_union

from lib.stl import Mesh
from lib.typeset import Face, extrude


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _quad(p0, p1, p2, p3, normal):
    """Two triangles for a planar quad, wound so the normal points along `normal`."""
    out = []
    for a, b, c in [(p0, p1, p2), (p0, p2, p3)]:
        if _dot(_cross(_sub(b, a), _sub(c, a)), normal) < 0:
            out.append((a, c, b))
        else:
            out.append((a, b, c))
    return out


# ---------------------------------------------------------------- typography

def text_extrusion(word: str = "NITISH", width: float = 100.0, depth_ratio: float = 0.2,
                   tol: float = 0.35, steps: int = 2, tracking: float = 0.01) -> Mesh:
    """The name, extruded from Montserrat Black Italic outlines (simplified, then triangulated)."""
    face = Face("black-italic")
    parts, _ = face.model_contours(word, size=100.0, steps=steps, tracking=tracking)
    geom = unary_union([g for _, g in parts]).simplify(tol, preserve_topology=True)
    minx, miny, maxx, maxy = geom.bounds
    k = width / (maxx - minx)
    cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
    geom = affine_transform(geom, [k, 0, 0, k, -cx * k, -cy * k])
    depth = depth_ratio * width
    mesh = Mesh("nitish-extrude", decimals=1)
    mesh.extend(extrude(geom, depth, z0=-depth / 2))
    return mesh


# ---------------------------------------------------------------- activity

def skyline(weeks, max_height: int = 12) -> Mesh:
    """Heightfield of contribution days. weeks: list of columns, each a list of 7 counts.

    Heights are sqrt-scaled against the busiest day, so quiet days remain visible. Integer
    coordinates keep the file small. Columns are weeks; rows are weekdays (Sunday first).
    """
    cols = len(weeks)
    rows = 7
    counts = [[(weeks[x][y] if y < len(weeks[x]) else 0) for y in range(rows)] for x in range(cols)]
    peak = max(max(col) for col in counts) or 1
    height = [[0 if c == 0 else max(1, round(max_height * math.sqrt(c / peak))) for c in col]
              for col in counts]

    def h(x, y):
        return height[x][y] if 0 <= x < cols and 0 <= y < rows else 0

    mesh = Mesh("contribution-skyline", decimals=0)
    up = (0.0, 0.0, 1.0)
    mesh.extend(_quad((0, 0, 0), (cols, 0, 0), (cols, rows, 0), (0, rows, 0), up))
    for x in range(cols):
        for y in range(rows):
            z = height[x][y]
            if z == 0:
                continue
            mesh.extend(_quad((x, y, z), (x + 1, y, z), (x + 1, y + 1, z), (x, y + 1, z), up))
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nz = h(x + dx, y + dy)
                if z <= nz:
                    continue
                if dx == 1:
                    e0, e1 = (x + 1, y), (x + 1, y + 1)
                elif dx == -1:
                    e0, e1 = (x, y + 1), (x, y)
                elif dy == 1:
                    e0, e1 = (x, y + 1), (x + 1, y + 1)
                else:
                    e0, e1 = (x + 1, y), (x, y)
                normal = (float(dx), float(dy), 0.0)
                mesh.extend(_quad((e0[0], e0[1], nz), (e1[0], e1[1], nz),
                                  (e1[0], e1[1], z), (e0[0], e0[1], z), normal))
    return mesh
