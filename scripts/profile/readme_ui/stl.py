"""ASCII STL writer with byte-level control.

GitHub renders ```stl fenced blocks as an interactive viewer. Coordinates are quantised to a fixed number of
decimals, facet normals are recomputed from the quantised vertices, degenerate facets are dropped, and byte counts
are exact, so the output is deterministic and its size can be budgeted.
"""

from __future__ import annotations

import math
import re

from .svg import fmt

_NAME = re.compile(r"[A-Za-z0-9_-]{1,40}")


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(v):
    length = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if not math.isfinite(length) or length <= 0.0:
        return None
    return (v[0] / length, v[1] / length, v[2] / length)


class Mesh:
    """A triangle soup written as one ASCII STL solid."""

    def __init__(self, name: str, decimals: int = 1):
        if not _NAME.fullmatch(name):
            raise ValueError(f"solid name must be a short ASCII token: {name!r}")
        self.name = name
        self.decimals = decimals
        self.tris: list[tuple] = []

    def add(self, a, b, c):
        self.tris.append((a, b, c))

    def extend(self, tris):
        self.tris.extend(tris)

    def _quantise(self, p):
        return tuple(round(v, self.decimals) for v in p)

    def to_ascii(self):
        """Returns (text, facet_count). The text is pure ASCII with LF line endings."""
        out = [f"solid {self.name}"]
        kept = 0
        for tri in self.tris:
            a, b, c = (self._quantise(p) for p in tri)
            normal = _unit(_cross(_sub(b, a), _sub(c, a)))
            if normal is None:
                continue
            out.append("facet normal " + " ".join(fmt(v, 2) for v in normal))
            out.append("outer loop")
            for p in (a, b, c):
                out.append("vertex " + " ".join(fmt(v, self.decimals) for v in p))
            out.append("endloop")
            out.append("endfacet")
            kept += 1
        out.append(f"endsolid {self.name}")
        return "\n".join(out) + "\n", kept


def byte_length(text: str) -> int:
    return len(text.encode("utf-8"))
