"""Font files: licence check, HarfBuzz shaping, and glyph outlines.

Text never reaches an output as <text>. Each font's glyphs are drawn once as path data in em units, and every line of
text then places references to them. The output depends only on the font file and the string, never on a font
installed on a reader's machine.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

from .errors import FontError, LayoutError
from .svg import fmt

# A font whose licence cannot be read from its own files is refused. Its terms would be unchecked, and its outlines
# would ship inside a README.
ALLOWED_LICENCES = ("OFL-1.1", "Apache-2.0", "MIT", "CC0-1.0", "UFL-1.0")
GLYPH_DECIMALS = 4
_BLANK_CATEGORIES = {"Zs", "Zl", "Zp", "Cc", "Cf"}
_MIT = re.compile(r"\bmit licen[cs]e\b")


def detect_licence(*texts: str):
    """Identifies a licence from its text (a font's name table, or its licence file). None if unrecognised."""
    text = " ".join(" ".join(t.split()).lower() for t in texts if t)
    if "open font license" in text and "version 1.1" in text:
        return "OFL-1.1"
    if "apache license" in text and "2.0" in text:
        return "Apache-2.0"
    if _MIT.search(text):
        return "MIT"
    if "creative commons zero" in text or "cc0 1.0" in text:
        return "CC0-1.0"
    if "ubuntu font licence" in text:
        return "UFL-1.0"
    return None


def _ntos(value: float) -> str:
    return fmt(value, GLYPH_DECIMALS)


@dataclass(frozen=True)
class FontInfo:
    family: str
    licence: str
    file: str
    sha256: str


class FontFace:
    """One font file, read only. Construct once and reuse it."""

    def __init__(self, path, *, prefix="f", licence_file=None, sha256=None):
        path = Path(path)
        if not path.is_file():
            raise FontError("font file not found: %s" % path.name)
        data = path.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if sha256 is not None and digest != sha256.lower():
            raise FontError("%s: sha256 is %s, not the pinned %s" % (path.name, digest, sha256.lower()))
        try:
            tt = TTFont(str(path))
        except Exception as exc:  # fontTools raises several unrelated error types for damaged files
            raise FontError("%s: not a readable font file (%s)" % (path.name, type(exc).__name__)) from exc
        names = tt["name"]
        family = names.getDebugName(1) or path.stem
        licence = detect_licence(names.getDebugName(13) or "", names.getDebugName(14) or "")
        if licence is None and licence_file is not None and Path(licence_file).is_file():
            licence = detect_licence(Path(licence_file).read_text(encoding="utf-8", errors="replace"))
        if licence not in ALLOWED_LICENCES:
            raise FontError("%s: no recognised licence in the font or its licence file (allowed: %s)"
                            % (path.name, ", ".join(ALLOWED_LICENCES)))
        self.info = FontInfo(family=family, licence=licence, file=path.name, sha256=digest)
        self.prefix = prefix
        self.upem = tt["head"].unitsPerEm
        self.ascent = tt["hhea"].ascent / self.upem
        self.descent = -tt["hhea"].descent / self.upem
        self._glyphs = tt.getGlyphSet()
        self._order = tt.getGlyphOrder()
        self._cmap = tt.getBestCmap() or {}
        self._paths = {}
        self._hb = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))

    def missing(self, text: str):
        """Visible characters this font has no glyph for, sorted. An empty list means the text can be set."""
        return sorted({ch for ch in text
                       if ord(ch) not in self._cmap and unicodedata.category(ch) not in _BLANK_CATEGORIES})

    def run(self, text: str, tracking: float = 0.0):
        """Shapes a line. Returns ([(glyph id, pen x in em)], advance width in em)."""
        if not text:
            return [], 0.0
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(self._hb, buf, {"kern": True, "liga": False})
        glyphs = []
        x = 0.0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions):
            glyphs.append((info.codepoint, (x + pos.x_offset) / self.upem))
            x += pos.x_advance + tracking * self.upem
        width = (x - tracking * self.upem) / self.upem
        return glyphs, width

    def measure(self, text: str, size: float) -> float:
        """Advance width in pixels at the given font size."""
        return self.run(text)[1] * size

    def wrap(self, text: str, width: float, size: float, max_lines=None):
        """Greedy word wrap, measured with this font. A word too wide for the line breaks only after its hyphens, so
        'Montgomery-Hughes' can wrap as 'Montgomery-' and 'Hughes'. A word that still cannot fit raises rather than
        overflowing."""
        lines = []
        current = None  # the line being built, or None before the first piece
        for word in text.split():
            if self.measure(word, size) <= width:
                pieces = [(word, " ")]
            else:
                parts = word.split("-")
                halves = [part + "-" for part in parts[:-1]] + [parts[-1]]
                if len(parts) < 2 or any(self.measure(half, size) > width for half in halves):
                    raise LayoutError("a word is wider than the line at %g px: %r" % (size, word[:40]))
                pieces = [(halves[0], " ")] + [(half, "") for half in halves[1:]]
            for piece, joiner in pieces:
                if current is None:
                    current = piece
                    continue
                candidate = current + joiner + piece
                if self.measure(candidate, size) > width:
                    lines.append(current)
                    current = piece
                else:
                    current = candidate
        if current is not None:
            lines.append(current)
        if max_lines is not None and len(lines) > max_lines:
            raise LayoutError("needs %d lines at %g px, at most %d allowed" % (len(lines), size, max_lines))
        return lines

    def glyph_d(self, gid: int) -> str:
        """Path data for one glyph in em units, with y pointing down (so the baseline sits at y = 0). Cached."""
        if gid not in self._paths:
            name = self._order[gid]
            pen = SVGPathPen(self._glyphs, ntos=_ntos)
            self._glyphs[name].draw(TransformPen(pen, (1.0 / self.upem, 0, 0, -1.0 / self.upem, 0, 0)))
            self._paths[gid] = pen.getCommands()
        return self._paths[gid]
