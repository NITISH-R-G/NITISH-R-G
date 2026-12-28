"""Builds README.md and the SVG assets from a validated profile.

The build is a pure function of the profile and the font files: no clock, no network, no randomness. The same input
always produces the same bytes, which is what makes the output reviewable in a diff.

Three kinds of block reach the page:

* SVG components become one drawing in each colour mode, wrapped in a theme-aware picture.
* Markdown components write their Markdown, and any drawings they declare (buttons, cards) are placed where they mark
  ``{{drawing:N}}``.
* Containers (expandable sections) hold child blocks. A child can be an SVG component, so an expanded card can show a
  full drawing, while the collapsed card stays a normal image beside a native disclosure control.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from html import escape
from pathlib import Path

from . import components  # noqa: F401  (importing the package registers the component catalogue)
from ._version import __version__
from .errors import BuildError, PrivacyError
from .layout import Ctx, Frame
from .markdown import anchor, details, html_text
from .motion import REVEAL_CSS, draw_css, flow_css
from .privacy import scan
from .profile import parse_profile
from .registry import REGISTRY, Drawing, Options, render_block
from .stages import RENDER
from .svg import document
from .tokens import Theme, load_theme

# 60 percent of GitHub's 512 KiB README limit, so a profile keeps room to grow and the rendered page stays fast.
README_BYTE_BUDGET = 314_572
ASSET_WARN_BYTES = 200 * 1024
DRAWING_MARKER = re.compile(r"\{\{drawing:(\d+)\}\}")


@dataclass(frozen=True)
class Span:
    """Where one block's Markdown sits in README.md, as a character range, so a tool can show one block at a time."""

    index: int
    component: str
    id: str | None
    start: int
    end: int


@dataclass
class Build:
    readme: str
    assets: dict = field(default_factory=dict)  # relative path (forward slashes) -> SVG document text
    warnings: list = field(default_factory=list)
    attribution: str = ""
    manifest: list = field(default_factory=list)  # one entry per asset: name, block id, component, colour mode
    spans: list = field(default_factory=list)  # one Span per top-level block, in profile order


def _motion_css(animation: str, rendered) -> str:
    if animation == "stagger-reveal":
        return REVEAL_CSS
    if animation == "draw-axis":
        return draw_css()
    if animation == "pulse-flow" and rendered.flow_steps:
        return flow_css(rendered.flow_steps)
    return ""


def _svg(node, theme: Theme, mode: str, width: int, *, title: str, desc: str, css: str, animation: str) -> str:
    """Lays out one drawing at one width for one colour mode and returns the complete SVG document."""
    ctx = Ctx(theme=theme, mode=mode, animation=animation)
    height = max(1, math.ceil(node.measure(ctx, width)))
    body = node.paint(ctx, 0, 0, width)
    return document(width, height, body, title=title, desc=desc, css=css, defs=ctx.defs)


def render_svg(rendered, theme: Theme, mode: str, animation: str) -> str:
    """Lays out one SVG component for one colour mode and returns the complete document."""
    return _svg(rendered.node, theme, mode, theme.canvas_width, title=rendered.title, desc=rendered.desc,
                css=_motion_css(animation, rendered), animation=animation)


def _join(asset_dir: str, name: str) -> str:
    return "%s/%s" % (asset_dir, name) if asset_dir else name


def _picture(light: str, dark: str, alt: str, width: int) -> str:
    img = '<img alt="%s" src="%s" width="%d">' % (html_text(alt), escape(light, quote=True), width)
    return ('<picture><source media="(prefers-color-scheme: dark)" srcset="%s">%s</picture>'
            % (escape(dark, quote=True), img))


class _Emitter:
    """Walks the validated blocks, writes every drawing once per colour mode, and returns the Markdown."""

    def __init__(self, theme: Theme, asset_dir: str, *, stills=False):
        self.theme = theme
        self.stills = stills
        self.asset_dir = asset_dir
        self.assets: dict = {}
        self.manifest: list = []
        self.warnings: list = []

    def _write(self, base: str, drawing: Drawing, rendered_css: str, animation: str, block_id, component: str):
        node = drawing.node
        width = drawing.width or self.theme.canvas_width
        if drawing.fit:
            node = Frame(node, 1.0)
            width = max(1, math.ceil(node.intrinsic_width(Ctx(theme=self.theme, mode="light"))))
        names = {}
        for mode in ("light", "dark"):
            name = _join(self.asset_dir, "%s.%s.svg" % (base, mode))
            if name in self.assets:
                raise BuildError("two drawings would write %s; give the blocks different ids" % name)
            svg = _svg(node, self.theme, mode, width, title=drawing.title, desc=drawing.desc or drawing.title,
                       css=rendered_css, animation=animation)
            size = len(svg.encode("utf-8"))
            if size > ASSET_WARN_BYTES:
                self.warnings.append("%s is %d KiB; large drawings load slowly on phones" % (name, size // 1024))
            self.assets[name] = svg
            self.manifest.append({"name": name, "block": block_id or base, "component": component, "mode": mode,
                                  "width": width})
            names[mode] = name
        picture = _picture(names["light"], names["dark"], drawing.desc or drawing.title, width)
        if self.stills and rendered_css:
            sources = []
            for mode in ("dark", "light"):
                name = _join(self.asset_dir, "%s.still.%s.svg" % (base, mode))
                self.assets[name] = _svg(node, self.theme, mode, width, title=drawing.title,
                                         desc=drawing.desc or drawing.title, css="", animation="none")
                self.manifest.append({"name": name, "block": block_id or base, "component": component,
                                      "mode": mode, "width": width, "still": True})
                media = "(prefers-reduced-motion: reduce)"
                if mode == "dark":
                    media += " and (prefers-color-scheme: dark)"
                sources.append('<source media="%s" srcset="%s">' % (media, escape(name, quote=True)))
            picture = picture.replace("<picture>", "<picture>" + "".join(sources), 1)
        return picture

    def block(self, block: dict, base: str) -> str:
        comp = REGISTRY[block["component"]]
        animation = block["animation"]
        block_id = block["id"]
        if comp.container:
            children = [self.block(child, "%s-%d" % (base, number + 1))
                        for number, child in enumerate(block["props"]["children"])]
            body = details(block["props"]["summary"], "\n\n".join(children), open_=block["variant"] == "open")
        elif comp.kind == "svg":
            rendered = render_block(block, Options(mode="light", animation=animation))
            drawing = Drawing(node=rendered.node, title=rendered.title, desc=rendered.desc)
            picture = self._write(base, drawing, _motion_css(animation, rendered), animation, block_id,
                                  block["component"])
            if block["link"]:
                picture = '<a href="%s">%s</a>' % (escape(block["link"], quote=True), picture)
            body = '<p align="%s">\n%s\n</p>' % (block["align"], picture)
        else:
            rendered = render_block(block, Options(mode="light", animation=animation))
            body = rendered.markdown

            def place(match):
                index = int(match.group(1))
                if index >= len(rendered.drawings):
                    raise BuildError("%s refers to drawing %d, but has %d" % (comp.name, index,
                                                                              len(rendered.drawings)))
                return self._write("%s-%d" % (base, index + 1), rendered.drawings[index],
                               _motion_css(animation, rendered), animation,
                                   block_id, block["component"])

            body = DRAWING_MARKER.sub(place, body)
            if block["align"] == "center":
                body = '<div align="center">\n\n%s\n\n</div>' % body
        if block_id:
            body = anchor(block_id) + "\n\n" + body
        return body


def build(profile, *, theme: Theme | None = None, font_dir=None, stills=False) -> Build:
    """Validates and renders a resolved profile (renderer input). Raises ValidationError, LayoutError, FontError,
    PrivacyError or BuildError. An authored profile with data references must go through profile.resolve first."""
    clean = parse_profile(profile, RENDER)
    theme = theme or load_theme(clean["theme"], font_dir=font_dir)
    asset_dir = clean["asset_dir"].strip("/")
    emitter = _Emitter(theme, asset_dir, stills=stills)
    parts = []
    for index, block in enumerate(clean["blocks"]):
        base = block["id"] or "%s-%d" % (block["component"], index + 1)
        parts.append(emitter.block(block, base))
    header = [
        "<!-- Generated by readme-ui %s from the profile. Edit the profile, then regenerate. -->" % __version__,
        "<!-- %s -->" % theme.attribution(),
    ]
    pieces = header + parts
    readme = "\n\n".join(pieces) + "\n"
    spans = []
    cursor = 0
    for number, piece in enumerate(pieces):
        if number >= len(header):
            position = number - len(header)
            block = clean["blocks"][position]
            spans.append(Span(index=position, component=block["component"], id=block["id"], start=cursor,
                              end=cursor + len(piece)))
        cursor += len(piece) + 2  # the "\n\n" that joins one piece to the next

    def strings(value):
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            for item in value.values():
                yield from strings(item)
        elif isinstance(value, list):
            for item in value:
                yield from strings(item)

    custom = [(rule["name"], re.compile(rule["pattern"]))
              for rule in (clean.get("privacy") or {}).get("rules", [])]
    problems = []
    for value in strings(clean["blocks"]):
        problems.extend("a profile value: %s" % name for name, _line in scan(value, custom))
    plain = re.sub(r"\\(?=\W)", "", readme)  # undo Markdown escapes so a token is matched as typed
    problems.extend("README.md line %d: %s" % (line, name) for name, line in scan(plain, custom))
    for name, svg in emitter.assets.items():
        problems.extend("%s line %d: %s" % (name, line, rule) for rule, line in scan(svg, custom))
    if problems:
        raise PrivacyError("privacy rules matched (only rule names and lines are shown): " + "; ".join(problems))

    size = len(readme.encode("utf-8"))
    if size > README_BYTE_BUDGET:
        raise BuildError("README.md is %d bytes; the budget is %d (60 percent of GitHub's 512 KiB limit)"
                         % (size, README_BYTE_BUDGET))
    return Build(readme=readme, assets=emitter.assets, warnings=emitter.warnings, attribution=theme.attribution(),
                 manifest=emitter.manifest, spans=spans)


def stale_assets(result: Build, root) -> list:
    """Generated-looking SVGs in the asset folders that this build no longer produces. They are reported, not deleted."""
    root = Path(root)
    produced = set(result.assets)
    stale = []
    for directory in sorted({str(Path(name).parent.as_posix()) for name in produced}):
        folder = root / directory
        if not folder.is_dir():
            continue
        for candidate in sorted(folder.glob("*.svg")):
            if not (candidate.name.endswith(".light.svg") or candidate.name.endswith(".dark.svg")):
                continue
            rel = candidate.relative_to(root).as_posix()
            if rel not in produced:
                stale.append(rel)
    return stale


def write_build(result: Build, out_dir) -> list:
    """Writes README.md and the assets with exact bytes (LF, UTF-8). Returns stale generated files, untouched."""
    root = Path(out_dir)
    root.mkdir(parents=True, exist_ok=True)
    (root / "README.md").write_bytes(result.readme.encode("utf-8"))
    for name, svg in sorted(result.assets.items()):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(svg.encode("utf-8"))
    return stale_assets(result, root)


def write_preview(result: Build, out_dir, title: str = "readme-ui preview") -> Path:
    """Writes preview.html beside the README: every drawing in both colour modes, at a phone-sized column."""
    rows = []
    for name in sorted(result.assets):
        if not name.endswith(".light.svg"):
            continue
        dark = name[: -len(".light.svg")] + ".dark.svg"
        rows.append(
            "<section><h2>" + escape(name) + "</h2>"
            '<div class="row"><div class="cell light">'
            '<img src="' + escape(name, quote=True) + '" alt=""></div>'
            '<div class="cell dark">'
            '<img src="' + escape(dark, quote=True) + '" alt=""></div></div></section>'
        )
    page = (
        '<!doctype html>\n<meta charset="utf-8">\n<title>' + escape(title) + "</title>\n"
        "<style>body{font-family:system-ui,sans-serif;margin:16px;color:#111}h2{word-break:break-all}"
        ".row{display:flex;gap:16px;flex-wrap:wrap;align-items:flex-start}"
        ".cell{width:100%;max-width:375px;padding:12px;box-sizing:border-box}"
        ".light{background:#fff;color:#000}.dark{background:#000;color:#fff}"
        "img{display:block;max-width:100%;height:auto}</style>\n"
        "<h1>" + escape(title) + "</h1>\n" + "\n".join(rows) + "\n"
    )
    target = Path(out_dir) / "preview.html"
    target.write_bytes(page.encode("utf-8"))
    return target
