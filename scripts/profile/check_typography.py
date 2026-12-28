"""Checks that the profile's text is the supplied Montserrat Italic, measured against the font files.

1. Faces: the five Montserrat Italic files are present and carry the SIL Open Font License 1.1.
2. Header and chart: the outlines lib/svgkit.py writes (used by outline_shieldcn.py) match the font's own glyph
   outlines, glyph by glyph, with pen positions from HarfBuzz (kerning on), for all five weights.
3. Badges and groups: the text the vendored shieldcn renderer draws (satori, with the Montserrat faces registered in
   place of shieldcn's typefaces) matches the font's ink extents and baseline at each weight. Each run is reported as
   kerned or unkerned, because the renderer does not apply every letter-pair adjustment (see TYPOGRAPHY.md).

Usage: python scripts/profile/check_typography.py   (exit status 0 when every check passes)
Check 3 needs node and the shieldcn dependencies installed under scripts/profile/shieldcn/node_modules.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FONT_DIR = HERE.parent.parent / "fonts" / "montserrat"
SHIELDCN = HERE / "shieldcn"
sys.path.insert(0, str(HERE))

import uharfbuzz as hb  # noqa: E402
from fontTools.pens.boundsPen import BoundsPen  # noqa: E402
from fontTools.pens.svgPathPen import SVGPathPen  # noqa: E402
from fontTools.pens.transformPen import TransformPen  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402
from lib.svgkit import face  # noqa: E402
from readme_ui.fonts import detect_licence  # noqa: E402

SVG_FACES = {  # svgkit weight name -> file
    "black": "Montserrat-BlackItalic.ttf",
    "semibold": "Montserrat-SemiBoldItalic.ttf",
    "medium": "Montserrat-MediumItalic.ttf",
    "regular": "Montserrat-Italic.ttf",
    "light": "Montserrat-LightItalic.ttf",
}
BADGE_FACES = {  # CSS weight -> file, as registered by montserrat-fonts.ts
    300: "Montserrat-LightItalic.ttf",
    400: "Montserrat-Italic.ttf",
    500: "Montserrat-MediumItalic.ttf",
    600: "Montserrat-SemiBoldItalic.ttf",
}
BADGE_RUNS = ["H", "Hg", "AV", "commits", "2026", "Montserrat"]
BADGE_SIZE = 200.0
BADGE_TOL = 0.6  # px: satori writes 0.1 px precision and curves are sampled at 16 steps
SVG_TOL = 0.06  # px: svgkit writes one decimal place
SVG_SAMPLE = "Hg Aa 2026"
SVG_SIZE, SVG_X, SVG_BASELINE = 24.0, 10.0, 30.0
TOKEN = re.compile(r"[A-Za-z]|-?\d*\.?\d+(?:e-?\d+)?")
PATH_TOKEN = re.compile(r"[MmLlHhVvCcQqZz]|-?\d*\.?\d+(?:e-?\d+)?")


def check_faces() -> list[str]:
    problems = []
    for name in sorted(set(SVG_FACES.values())):
        path = FONT_DIR / name
        if not path.is_file():
            problems.append("missing %s" % name)
            continue
        names = TTFont(str(path))["name"]
        licence = detect_licence(names.getDebugName(13) or "", names.getDebugName(14) or "")
        if licence != "OFL-1.1":
            problems.append("%s carries licence %r, not OFL-1.1" % (name, licence))
    if not (FONT_DIR / "OFL.txt").is_file():
        problems.append("OFL.txt is missing")
    return problems


def _same_outline(drawn: str, expected: str):
    left, right = TOKEN.findall(drawn), TOKEN.findall(expected)
    if len(left) != len(right):
        return "%d tokens against %d" % (len(left), len(right))
    for a, b in zip(left, right):
        if a.isalpha() or b.isalpha():
            if a != b:
                return "command %s against %s" % (a, b)
        elif abs(float(a) - float(b)) > SVG_TOL:
            return "%s against %s" % (a, b)
    return None


def check_svg_text() -> list[str]:
    problems = []
    for weight, name in SVG_FACES.items():
        path = FONT_DIR / name
        font = TTFont(str(path))
        upem = font["head"].unitsPerEm
        scale = SVG_SIZE / upem
        glyphs, cmap = font.getGlyphSet(), font.getBestCmap()
        buf = hb.Buffer()
        buf.add_str(SVG_SAMPLE)
        buf.guess_segment_properties()
        hb.shape(hb.Font(hb.Face(hb.Blob.from_file_path(str(path)))), buf, {"kern": True, "liga": False})
        pen_x, origins = SVG_X, []
        for char, position in zip(SVG_SAMPLE, buf.glyph_positions):
            origins.append((char, pen_x + position.x_offset * scale))
            pen_x += position.x_advance * scale
        origins = [(char, x) for char, x in origins if char != " "]
        items, _width = face(weight).svg_paths(SVG_SAMPLE, SVG_SIZE, SVG_X, SVG_BASELINE)
        if len(items) != len(origins):
            problems.append("%s: %d glyphs drawn, %d expected" % (name, len(items), len(origins)))
            continue
        for item, (char, expected_x) in zip(items, origins):
            if abs(item["x"] - expected_x) > SVG_TOL:
                problems.append("%s: %r at x=%.2f, HarfBuzz gives %.2f" % (name, char, item["x"], expected_x))
                break
            pen = SVGPathPen(glyphs)
            glyphs[cmap[ord(char)]].draw(
                TransformPen(pen, (scale, 0, 0, -scale, item["x"], SVG_BASELINE)))
            difference = _same_outline(item["d"], pen.getCommands())
            if difference:
                problems.append("%s: outline of %r differs (%s)" % (name, char, difference))
                break
    return problems


def _path_points(d: str):
    """Sample points of an SVG path made of M, L, H, V, Q, C and Z, absolute or relative."""
    tokens = PATH_TOKEN.findall(d)
    points, i, command = [], 0, None
    x = y = start_x = start_y = 0.0

    def take(count):
        nonlocal i
        values = [float(v) for v in tokens[i:i + count]]
        i += count
        return values

    while i < len(tokens):
        if tokens[i].isalpha():
            command = tokens[i]
            i += 1
            if command in "Zz":
                x, y = start_x, start_y
                continue
        relative, kind = command.islower(), command.upper()
        if kind == "M":
            nx, ny = take(2)
            x, y = (x + nx, y + ny) if relative else (nx, ny)
            start_x, start_y = x, y
            points.append((x, y))
            command = "l" if relative else "L"  # later pairs after M are line-tos
        elif kind == "L":
            nx, ny = take(2)
            x, y = (x + nx, y + ny) if relative else (nx, ny)
            points.append((x, y))
        elif kind == "H":
            (nx,) = take(1)
            x = x + nx if relative else nx
            points.append((x, y))
        elif kind == "V":
            (ny,) = take(1)
            y = y + ny if relative else ny
            points.append((x, y))
        elif kind == "Q":
            cx, cy, ex, ey = take(4)
            if relative:
                cx, cy, ex, ey = cx + x, cy + y, ex + x, ey + y
            for step in range(1, 17):
                t = step / 16
                points.append(((1 - t) ** 2 * x + 2 * (1 - t) * t * cx + t * t * ex,
                               (1 - t) ** 2 * y + 2 * (1 - t) * t * cy + t * t * ey))
            x, y = ex, ey
        elif kind == "C":
            c1x, c1y, c2x, c2y, ex, ey = take(6)
            if relative:
                c1x, c1y, c2x, c2y, ex, ey = c1x + x, c1y + y, c2x + x, c2y + y, ex + x, ey + y
            for step in range(1, 17):
                t = step / 16
                a, b = (1 - t) ** 3, 3 * (1 - t) ** 2 * t
                c, d = 3 * (1 - t) * t * t, t ** 3
                points.append((a * x + b * c1x + c * c2x + d * ex, a * y + b * c1y + c * c2y + d * ey))
            x, y = ex, ey
        else:
            raise ValueError("unsupported path command %r" % command)
    return points


def _extents(points):
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return min(xs), max(xs), min(ys), max(ys)


def _font_extents(path: Path, text: str, kern: bool):
    font = TTFont(str(path))
    upem = font["head"].unitsPerEm
    scale = BADGE_SIZE / upem
    glyphs, order = font.getGlyphSet(), font.getGlyphOrder()
    buf = hb.Buffer()
    buf.add_str(text)
    buf.guess_segment_properties()
    hb.shape(hb.Font(hb.Face(hb.Blob.from_file_path(str(path)))), buf, {"kern": kern, "liga": False})
    pen, boxes = 0.0, []
    for info, position in zip(buf.glyph_infos, buf.glyph_positions):
        bounds = BoundsPen(glyphs)
        glyphs[order[info.codepoint]].draw(bounds)
        if bounds.bounds:
            x0, y0, x1, y1 = bounds.bounds
            origin = pen + position.x_offset * scale
            # SVG y points down, so the baseline is y = 0 and capitals rise to negative y
            boxes.append((origin + x0 * scale, origin + x1 * scale, -y1 * scale, -y0 * scale))
        pen += position.x_advance * scale
    return (min(b[0] for b in boxes), max(b[1] for b in boxes),
            min(b[2] for b in boxes), max(b[3] for b in boxes))


def _svg_d(svg: str) -> str:
    return " ".join(re.findall(r'<path[^>]*\sd="([^"]+)"', svg))


def render_badge_runs() -> dict:
    result = subprocess.run(["node", str(SHIELDCN / "check_badge_text.mjs")], cwd=str(SHIELDCN),
                            capture_output=True, text=True, encoding="utf-8")
    if result.returncode != 0:
        raise RuntimeError("node could not render the badge runs: %s" % (result.stderr.strip() or "no output"))
    return json.loads(result.stdout)


def check_badge_text():
    problems, notes = [], {}
    runs = render_badge_runs()
    for weight, name in BADGE_FACES.items():
        path = FONT_DIR / name
        h_satori = _extents(_path_points(_svg_d(runs["%d|H" % weight])))
        baseline = h_satori[3]  # the bottom of an H sits on the baseline
        origin = h_satori[0] - _font_extents(path, "H", kern=True)[0]
        for text in BADGE_RUNS:
            points = _path_points(_svg_d(runs["%d|%s" % (weight, text)]))
            if not points:
                problems.append("%d %r: no path data" % (weight, text))
                continue
            got = _extents(points)
            got = (got[0] - origin, got[1] - origin, got[2] - baseline, got[3] - baseline)
            kerned = max(abs(a - b) for a, b in zip(got, _font_extents(path, text, kern=True)))
            unkerned = max(abs(a - b) for a, b in zip(got, _font_extents(path, text, kern=False)))
            if min(kerned, unkerned) > BADGE_TOL:
                problems.append("%d %r: ink extents differ from the font by %.2f px"
                                % (weight, text, min(kerned, unkerned)))
                continue
            # The residual of the better layout decides; both can fall inside the tolerance for short runs.
            if abs(kerned - unkerned) < 0.05:
                layout = "no kerning pairs"
            elif kerned < unkerned:
                layout = "kerned"
            else:
                layout = "unkerned (font pairs omitted)"
            notes.setdefault(weight, []).append("%s %s" % (text, layout))
    return problems, notes


def main() -> int:
    failures = []
    faces = check_faces()
    print("faces: %s" % ("five Montserrat Italic files, OFL-1.1" if not faces else "; ".join(faces)))
    failures += faces
    svg_problems = check_svg_text()
    print("header and chart (svgkit): %s" % (
        "all five weights match the font outlines and HarfBuzz positions" if not svg_problems
        else "; ".join(svg_problems)))
    failures += svg_problems
    try:
        badge_problems, notes = check_badge_text()
    except (RuntimeError, OSError) as error:
        badge_problems, notes = [str(error)], {}
    for weight, runs_text in notes.items():
        print("  weight %d: %s" % (weight, "; ".join(runs_text)))
    print("badges and groups (satori): %s" % (
        "ink extents and baseline match the font at every weight" if not badge_problems
        else "; ".join(badge_problems)))
    failures += badge_problems
    print("RESULT: %s" % ("PASS" if not failures else "FAIL (%d problem(s))" % len(failures)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
