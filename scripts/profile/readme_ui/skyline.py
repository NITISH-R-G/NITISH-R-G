"""Heightfield model: one column per week, one block per day, height growing with the square root of the day's count.

Heights are square-root scaled against the busiest day, so quiet days stay visible. Coordinates are integers, which
keeps the STL small. Columns are weeks; rows are weekdays, Sunday first.
"""

from __future__ import annotations

import math

from .stl import Mesh

DAYS = 7


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _quad(p0, p1, p2, p3, normal):
    """Two triangles for a planar quad, wound so the normal points along ``normal``."""
    out = []
    for a, b, c in [(p0, p1, p2), (p0, p2, p3)]:
        if _dot(_cross(_sub(b, a), _sub(c, a)), normal) < 0:
            out.append((a, c, b))
        else:
            out.append((a, b, c))
    return out


def skyline(weeks, max_height: int = 12, name: str = "activity-skyline") -> Mesh:
    """``weeks`` is a list of columns, each a list of seven non-negative counts (Sunday first)."""
    cols = len(weeks)
    counts = [[(weeks[x][y] if y < len(weeks[x]) else 0) for y in range(DAYS)] for x in range(cols)]
    peak = max(max(col) for col in counts) or 1
    height = [[0 if c == 0 else max(1, round(max_height * math.sqrt(c / peak))) for c in col] for col in counts]

    def h(x, y):
        return height[x][y] if 0 <= x < cols and 0 <= y < DAYS else 0

    mesh = Mesh(name, decimals=0)
    up = (0.0, 0.0, 1.0)
    mesh.extend(_quad((0, 0, 0), (cols, 0, 0), (cols, DAYS, 0), (0, DAYS, 0), up))
    for x in range(cols):
        for y in range(DAYS):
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
