"""ASCII STL writer with byte-level control.

GitHub renders ```stl fenced blocks as an interactive viewer, and Markdown files over
512 KB display as raw text. So the writer quantises coordinates to a fixed number of
decimals, recomputes each facet normal from the quantised vertices, drops degenerate
facets, and reports exact byte counts.
"""

from __future__ import annotations

import math
import re

from .typeset import fmt

GITHUB_MARKDOWN_LIMIT = 512 * 1024  # bytes; larger Markdown files render as raw text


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
    """Triangle soup written as one ASCII STL solid."""

    def __init__(self, name: str, decimals: int = 1):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", name):
            raise ValueError(f"solid name must be a short ASCII token: {name!r}")
        self.name = name
        self.decimals = decimals
        self.tris: list[tuple] = []

    def add(self, a, b, c):
        self.tris.append((a, b, c))

    def extend(self, tris):
        self.tris.extend(tris)

    def _q(self, p):
        return tuple(round(v, self.decimals) for v in p)

    def to_ascii(self):
        """Returns (text, facet_count). Text is pure ASCII, LF line endings."""
        out = [f"solid {self.name}"]
        kept = 0
        for tri in self.tris:
            a, b, c = (self._q(p) for p in tri)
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

    def bounds(self):
        xs = [p[0] for t in self.tris for p in t]
        ys = [p[1] for t in self.tris for p in t]
        zs = [p[2] for t in self.tris for p in t]
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))


def fenced(stl_text: str) -> str:
    """The Markdown block GitHub renders as a 3D viewer."""
    if "```" in stl_text:
        raise ValueError("STL text must not contain a code fence")
    return "```stl\n" + stl_text + "```\n"


def byte_length(text: str) -> int:
    return len(text.encode("utf-8"))
