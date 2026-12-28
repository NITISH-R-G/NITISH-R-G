"""Outlines shieldcn header and chart text in Montserrat Italic and keeps every colour monochrome.

shieldcn draws the header and chart text as <text> in a system font stack, coloured from a dark or
light palette. For each mode this pass:
  1. maps every colour to ink: #FFFFFF on the dark variant, #000000 on the light one. Opacity is the
     colour's contrast with the background (its lightness on dark, its darkness on light), so the
     hierarchy comes from opacity rather than from other hues;
  2. replaces each <text> with Montserrat Italic outlines from lib/svgkit.py;
  3. checks the result: well-formed XML, no <text>, and no colour other than black or white.

Badges and stack groups already come from render.mjs in ink. They are copied after the same check.
Output folders are pruned, so a file that the pipeline no longer produces cannot linger in the repo.

Run after render.mjs:  python scripts/profile/outline_shieldcn.py
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

from lib.svgkit import face, num

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")

REPO = Path(__file__).resolve().parents[2]
RAW = REPO / "scripts" / "profile" / "shieldcn" / ".raw"
ASSETS = REPO / "assets" / "profile"
MODES = ("dark", "light")

# (raw folder, output folder, file stem, scale by font size). The chart is drawn at 400 px and shown at
# about 343 px on a phone, so its axis labels (11 px) and its legend and subtitle (12 px) are enlarged.
# The title (16 px) keeps its size: enlarging it runs past the chart's right edge.
OUTLINED = [
    ("header", "header", "hero", {}),
    ("charts", "charts", "commit-history", {"11": 1.4, "12": 1.2}),
]
COPIED = [("badges", "badges"), ("groups", "groups")]
OUTPUT_FOLDERS = ("header", "charts", "badges", "groups")

WEIGHT = {
    "300": "light", "400": "regular", "500": "medium", "600": "semibold",
    "700": "black", "800": "black", "900": "black", "normal": "regular", "bold": "semibold",
}
PAINT = {"fill": "fill-opacity", "stroke": "stroke-opacity", "stop-color": "stop-opacity"}
HEX_FULL = re.compile(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})")
RGB_FULL = re.compile(r"rgba?\(\s*(\d{1,3})\s*,\s*(\d{1,3})\s*,\s*(\d{1,3})\s*(?:,\s*([\d.]+)\s*)?\)")
ANY_HEX = re.compile(r"#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})\b")
ANY_RGB = re.compile(r"rgba?\([^)]*\)")
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse(value: str):
    """Return (rgb, alpha) for a hex or rgb(a) colour, or None for anything else (url(), none)."""
    value = value.strip()
    hex_match = HEX_FULL.fullmatch(value)
    if hex_match:
        digits = hex_match.group(1)
        if len(digits) == 3:
            digits = "".join(c * 2 for c in digits)
        return tuple(int(digits[i:i + 2], 16) for i in (0, 2, 4)), 1.0
    rgb_match = RGB_FULL.fullmatch(value)
    if rgb_match:
        rgb = tuple(int(rgb_match.group(i)) for i in (1, 2, 3))
        alpha = float(rgb_match.group(4)) if rgb_match.group(4) else 1.0
        return rgb, alpha
    return None


def to_ink(rgb, alpha: float, mode: str):
    lum = (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255
    if mode == "dark":
        return WHITE, alpha * lum
    return BLACK, alpha * (1 - lum)


def recolour(root, mode: str) -> None:
    for el in root.iter():
        for attr, opacity_attr in PAINT.items():
            value = el.get(attr)
            parsed = parse(value) if value is not None else None
            if parsed is None:
                continue
            rgb, alpha = to_ink(parsed[0], parsed[1], mode)
            el.set(attr, "#%02X%02X%02X" % rgb)
            combined = float(el.get(opacity_attr, "1")) * alpha
            if combined >= 0.995:
                el.attrib.pop(opacity_attr, None)
            else:
                el.set(opacity_attr, num(combined))


def tracking_em(el) -> float:
    """letter-spacing in em, the unit svgkit uses. shieldcn sets -0.02em on header titles."""
    raw = el.get("letter-spacing")
    if not raw:
        return 0.0
    if raw.endswith("em"):
        return float(raw[:-2])
    if raw.endswith("px"):
        return float(raw[:-2]) / float(el.get("font-size", "12"))
    raise ValueError(f"unsupported letter-spacing {raw!r}")


def outline(root, scales: dict[str, float]) -> None:
    parents = {child: parent for parent in root.iter() for child in parent}
    for el in list(root.iter()):
        if local(el.tag) != "text":
            continue
        parent = parents[el]
        content = "".join(el.itertext()).strip()
        fill = el.get("fill")
        weight = WEIGHT.get(el.get("font-weight", "400"))
        if fill is None or weight is None:
            raise ValueError(f"text needs a fill and a known font-weight: {dict(el.attrib)}")
        items = []
        if content:
            items, _ = face(weight).svg_paths(
                content,
                float(el.get("font-size", "12")) * scales.get(el.get("font-size", "12"), 1.0),
                float(el.get("x", "0")),
                float(el.get("y", "0")),
                anchor=el.get("text-anchor", "start"),
                tracking=tracking_em(el),
            )
        data = " ".join(item["d"] for item in items)
        index = list(parent).index(el)
        parent.remove(el)
        if data:
            path = ET.Element(f"{{{SVG_NS}}}path", {"d": data, "fill": fill})
            if el.get("fill-opacity"):
                path.set("fill-opacity", el.get("fill-opacity"))
            parent.insert(index, path)


def check_colours(markup: str, source: Path) -> None:
    for match in ANY_HEX.finditer(markup):
        if match.group(1).lower() not in ("fff", "ffffff", "000", "000000"):
            raise RuntimeError(f"{source}: #{match.group(1)} is not black or white")
    for match in ANY_RGB.finditer(markup):
        parsed = parse(match.group(0))
        if parsed is None or parsed[0] not in (BLACK, WHITE):
            raise RuntimeError(f"{source}: {match.group(0)} is not black or white")


def validate(svg: str, source: Path) -> None:
    root = ET.fromstring(svg)  # raises on malformed XML
    if any(local(el.tag) == "text" for el in root.iter()):
        raise RuntimeError(f"{source}: <text> remains after outlining")
    check_colours(svg, source)


def write(svg: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text("\n".join(line.rstrip() for line in svg.split("\n")), encoding="utf-8", newline="\n")


def prune(written: set[Path]) -> list[Path]:
    """Remove generated files that this run did not produce, and the stale raw chart folder."""
    removed = []
    for folder in OUTPUT_FOLDERS:
        for path in (ASSETS / folder).glob("*.svg"):
            if path not in written:
                path.unlink()
                removed.append(path)
    stale = ASSETS / "charts" / "raw"
    if stale.exists():
        shutil.rmtree(stale)
        removed.append(stale)
    return removed


def main() -> int:
    if not RAW.exists():
        print("no raw output: run `node render.mjs` in scripts/profile/shieldcn first", file=sys.stderr)
        return 1
    written: set[Path] = set()
    for raw_folder, out_folder, stem, scales in OUTLINED:
        for mode in MODES:
            source = RAW / raw_folder / f"{stem}.{mode}.svg"
            root = ET.fromstring(source.read_text(encoding="utf-8"))
            recolour(root, mode)
            outline(root, scales)
            svg = ET.tostring(root, encoding="unicode") + "\n"
            validate(svg, source)
            destination = ASSETS / out_folder / f"{stem}.{mode}.svg"
            write(svg, destination)
            written.add(destination)
            print(f"{destination.relative_to(REPO)}  {len(svg)} chars")
    for raw_folder, out_folder in COPIED:
        for source in sorted((RAW / raw_folder).glob("*.svg")):
            svg = source.read_text(encoding="utf-8")
            validate(svg, source)
            destination = ASSETS / out_folder / source.name
            write(svg, destination)
            written.add(destination)
    removed = prune(written)
    for path in removed:
        print(f"removed stale {path.relative_to(REPO)}")
    print(f"wrote {len(written)} files; every file parses, has no <text>, and uses only black and white")
    return 0


if __name__ == "__main__":
    sys.exit(main())
