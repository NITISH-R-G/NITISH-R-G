"""Layout primitives.

A node measures its height for a width, then paints itself as SVG at a position. Cards and sections size to their
content, so nothing is clipped: a box that needs another line grows, and a word that cannot fit raises a LayoutError
instead of overflowing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .errors import LayoutError
from .icons import ICONS
from .motion import reveal_style
from .svg import INK, PAGE, circle, fmt, num, rect, stroke_path
from .tokens import TYPE_ROLES, Theme

_PATH_DATA = re.compile(r"[MmLlHhVvCcSsQqTtZzAa0-9eE .,+\-]*")


@dataclass
class Ctx:
    """What a node needs to paint: the theme, colour mode, motion preset, and the glyph definitions collected so far."""

    theme: Theme
    mode: str
    animation: str = "none"
    defs: dict = field(default_factory=dict)

    @property
    def ink(self) -> str:
        return INK[self.mode]

    @property
    def page(self) -> str:
        return PAGE[self.mode]

    def opacity(self, tone: str) -> float:
        return self.theme.opacity[tone]

    def face(self, weight: str):
        return self.theme.face(weight)

    def glyph(self, face, gid: int):
        """Registers one glyph outline for this document and returns its reference key, or None for blank glyphs."""
        data = face.glyph_d(gid)
        if not data:
            return None
        key = "%s%d" % (face.prefix, gid)
        self.defs[key] = data
        return key


def text_run(ctx: Ctx, face, text: str, size: float, x: float, y: float, *, anchor: str = "start", fill=None,
             opacity: float = 1.0):
    """Outlines one line of text. Returns (svg, width in px). Raises LayoutError if the font lacks a character."""
    missing = face.missing(text)
    if missing:
        raise LayoutError("font %s has no glyph for %s" % (face.info.family, ", ".join(repr(c) for c in missing)))
    glyphs, width_em = face.run(text)
    width = width_em * size
    if not glyphs:
        return "", width
    offset = {"start": 0.0, "middle": width / 2.0, "end": width}[anchor]
    uses = []
    for gid, pen in glyphs:
        key = ctx.glyph(face, gid)
        if key is not None:
            uses.append('<use href="#%s" x="%s"/>' % (key, fmt(pen, 4)))
    if not uses:
        return "", width
    attrs = 'fill="%s"' % (fill or ctx.ink)
    if opacity < 1:
        attrs += ' fill-opacity="%s"' % num(opacity)
    transform = 'transform="translate(%s %s) scale(%s)"' % (num(x - offset), num(y), fmt(size, 3))
    return "<g %s %s>%s</g>" % (attrs, transform, "".join(uses)), width


class Node:
    def measure(self, ctx: Ctx, width: float) -> float:
        raise NotImplementedError

    def paint(self, ctx: Ctx, x: float, y: float, width: float) -> str:
        raise NotImplementedError

    def intrinsic_width(self, ctx: Ctx) -> float:
        raise LayoutError("%s cannot sit beside other content" % type(self).__name__)


class Spacer(Node):
    def __init__(self, height: float):
        self.height = height

    def measure(self, ctx, width):
        return self.height

    def paint(self, ctx, x, y, width):
        return ""


class Text(Node):
    """Wrapped text, outlined to paths. ``role`` picks size, weight and tone from the type scale."""

    def __init__(self, value, role="body", *, tone=None, weight=None, size=None, align="start", max_lines=None,
                 fit_min=None):
        if role not in TYPE_ROLES:
            raise ValueError("unknown text role %r" % role)
        if align not in ("start", "middle", "end"):
            raise ValueError("unknown alignment %r" % align)
        self.value = " ".join(str(value).split())
        self.role = role
        self.tone = tone
        self.weight = weight
        self.size = size
        self.align = align
        self.max_lines = max_lines
        self.fit_min = fit_min  # when set, the text may shrink, one pixel at a time, down to this size to fit

    def style(self, ctx: Ctx):
        base = ctx.theme.roles[self.role]
        return (self.size or base.size, self.weight or base.weight, base.line_height, self.tone or base.tone)

    def fitted(self, ctx: Ctx, width: float):
        """Returns (size, lines): the largest size, not below fit_min, at which the text wraps within width and
        max_lines. Raises LayoutError when even the smallest allowed size does not fit."""
        size, weight, _, _ = self.style(ctx)
        face = ctx.face(weight)
        floor = size if self.fit_min is None else min(self.fit_min, size)
        while True:
            try:
                return size, face.wrap(self.value, width, size, self.max_lines)
            except LayoutError:
                smaller = max(floor, size - 1)
                if smaller == size:
                    raise
                size = smaller

    def lines(self, ctx: Ctx, width: float):
        return self.fitted(ctx, width)[1]

    def min_width(self, ctx: Ctx) -> float:
        """The narrowest this text can be drawn: its longest unbreakable piece, at the smallest size it may shrink to."""
        size, weight, _, _ = self.style(ctx)
        size = size if self.fit_min is None else min(self.fit_min, size)
        face = ctx.face(weight)
        pieces = []
        for word in self.value.split():
            parts = word.split("-")
            pieces.extend(part + "-" for part in parts[:-1])
            pieces.append(parts[-1])
        return max((face.measure(piece, size) for piece in pieces), default=0.0)

    def measure(self, ctx, width):
        if not self.value:
            return 0.0
        size, lines = self.fitted(ctx, width)
        _, _, line_height, _ = self.style(ctx)
        return len(lines) * size * line_height

    def intrinsic_width(self, ctx):
        size, weight, _, _ = self.style(ctx)
        return ctx.face(weight).measure(self.value, size)

    def paint(self, ctx, x, y, width):
        if not self.value:
            return ""
        size, lines = self.fitted(ctx, width)
        _, weight, line_height, tone = self.style(ctx)
        face = ctx.face(weight)
        box = (face.ascent + face.descent) * size
        first = y + (size * line_height - box) / 2.0 + face.ascent * size
        if self.align == "middle":
            anchor_x = x + width / 2.0
        elif self.align == "end":
            anchor_x = x + width
        else:
            anchor_x = x
        out = []
        for index, line in enumerate(lines):
            svg, _ = text_run(ctx, face, line, size, anchor_x, first + index * size * line_height,
                              anchor=self.align, opacity=ctx.opacity(tone))
            out.append(svg)
        return "".join(out)


class Bullets(Node):
    """Items with a small dot before each one. Used for highlights and facts."""

    INDENT = 18.0

    def __init__(self, items, role="body", tone="secondary", gap=8.0):
        self.items = [Text(item, role, tone=tone) for item in items]
        self.gap = gap

    def measure(self, ctx, width):
        if not self.items:
            return 0.0
        heights = [item.measure(ctx, width - self.INDENT) for item in self.items]
        return sum(heights) + self.gap * (len(heights) - 1)

    def paint(self, ctx, x, y, width):
        out = []
        cursor = y
        for item in self.items:
            size, _, line_height, _ = item.style(ctx)
            out.append(circle(x + 4.0, cursor + size * line_height / 2.0, 3.0, fill=ctx.ink,
                              fill_opacity=ctx.opacity("secondary")))
            out.append(item.paint(ctx, x + self.INDENT, cursor, width - self.INDENT))
            cursor += item.measure(ctx, width - self.INDENT) + self.gap
        return "".join(out)


class Stack(Node):
    """Children one above another. With ``reveal`` set, each child fades in, staggered, under stagger-reveal motion."""

    def __init__(self, children, gap: float = 12.0, reveal: bool = False):
        self.children = list(children)
        self.gap = gap
        self.reveal = reveal

    def measure(self, ctx, width):
        heights = [child.measure(ctx, width) for child in self.children]
        return sum(heights) + self.gap * max(0, len(heights) - 1)

    def paint(self, ctx, x, y, width):
        out = []
        cursor = y
        for index, child in enumerate(self.children):
            svg = child.paint(ctx, x, cursor, width)
            if svg and self.reveal and ctx.animation == "stagger-reveal":
                svg = '<g class="row" %s>%s</g>' % (reveal_style(index), svg)
            out.append(svg)
            cursor += child.measure(ctx, width) + self.gap
        return "".join(out)


class Row(Node):
    """A main column with an optional side element pinned to the right, such as a card action or a status."""

    def __init__(self, main: Node, side: Node | None = None, gap: float = 16.0):
        self.main = main
        self.side = side
        self.gap = gap

    def _split(self, ctx, width):
        if self.side is None:
            return width, 0.0
        side_width = self.side.intrinsic_width(ctx)
        return max(0.0, width - side_width - self.gap), side_width

    def measure(self, ctx, width):
        main_width, side_width = self._split(ctx, width)
        height = self.main.measure(ctx, main_width)
        if self.side is not None:
            height = max(height, self.side.measure(ctx, side_width))
        return height

    def paint(self, ctx, x, y, width):
        main_width, side_width = self._split(ctx, width)
        out = self.main.paint(ctx, x, y, main_width)
        if self.side is not None:
            out += self.side.paint(ctx, x + width - side_width, y, side_width)
        return out


def _narrowest(node: Node, ctx: Ctx) -> float:
    """The least width a node can be drawn at, from its unbreakable text. Grids use it to choose a column count."""
    if isinstance(node, Text):
        return node.min_width(ctx)
    if isinstance(node, Stack):
        return max((_narrowest(child, ctx) for child in node.children), default=0.0)
    if isinstance(node, Row):
        side = 0.0 if node.side is None else node.gap + node.side.intrinsic_width(ctx)
        return _narrowest(node.main, ctx) + side
    if isinstance(node, Card):
        return 2 * node.padding + _narrowest(node.body, ctx)
    return 0.0


class Grid(Node):
    """Equal-width cells in rows. Each row is as tall as its tallest cell.

    ``columns`` is a fixed count, or "auto": the most columns, up to ``max_columns``, at which every cell still fits its
    longest unbreakable word. A narrow canvas therefore uses fewer columns rather than failing."""

    def __init__(self, cells, columns, gap_x: float = 18.0, gap_y: float = 18.0, max_columns=None):
        if columns != "auto" and (not isinstance(columns, int) or columns < 1):
            raise ValueError("a grid needs at least one column, or columns='auto'")
        self.cells = list(cells)
        self.columns = columns
        self.gap_x = gap_x
        self.gap_y = gap_y
        self.max_columns = max_columns

    def _count(self, ctx, width):
        if self.columns != "auto":
            return self.columns
        limit = max(1, min(len(self.cells), self.max_columns or len(self.cells)))
        for count in range(limit, 0, -1):
            cell_w = (width - self.gap_x * (count - 1)) / count
            if all(_narrowest(cell, ctx) <= cell_w for cell in self.cells):
                return count
        return 1

    def _rows(self, count):
        return [self.cells[i:i + count] for i in range(0, len(self.cells), count)]

    def _cell_width(self, width, count):
        return (width - self.gap_x * (count - 1)) / count

    def measure(self, ctx, width):
        count = self._count(ctx, width)
        cell_w = self._cell_width(width, count)
        heights = [max(cell.measure(ctx, cell_w) for cell in row) for row in self._rows(count)]
        return sum(heights) + self.gap_y * max(0, len(heights) - 1)

    def paint(self, ctx, x, y, width):
        count = self._count(ctx, width)
        cell_w = self._cell_width(width, count)
        out = []
        cursor = y
        for row in self._rows(count):
            row_height = max(cell.measure(ctx, cell_w) for cell in row)
            for col, cell in enumerate(row):
                out.append(cell.paint(ctx, x + col * (cell_w + self.gap_x), cursor, cell_w))
            cursor += row_height + self.gap_y
        return "".join(out)


class Card(Node):
    """A frame around its body: outlined, filled with a faint surface, or plain (no frame)."""

    VARIANTS = ("outline", "filled", "plain")

    def __init__(self, body: Node, variant: str = "outline", padding: float = 24.0, radius: float = 12.0):
        if variant not in self.VARIANTS:
            raise ValueError("unknown card variant %r" % variant)
        self.body = body
        self.variant = variant
        self.padding = padding
        self.radius = radius

    def measure(self, ctx, width):
        return self.body.measure(ctx, width - 2 * self.padding) + 2 * self.padding

    def paint(self, ctx, x, y, width):
        height = self.measure(ctx, width)
        frame = ""
        if self.variant == "outline":
            frame = rect(x + 0.75, y + 0.75, width - 1.5, height - 1.5, rx=self.radius, stroke=ctx.ink,
                         stroke_opacity=ctx.opacity("line"), stroke_width=1.5)
        elif self.variant == "filled":
            frame = rect(x, y, width, height, rx=self.radius, fill=ctx.ink, fill_opacity=ctx.opacity("surface"))
        return frame + self.body.paint(ctx, x + self.padding, y + self.padding, width - 2 * self.padding)


class Badge(Node):
    """A pill with a label. ``solid`` is ink with page-coloured text; ``outline`` is a stroke; ``quiet`` is a tint."""

    HEIGHT = 28.0
    PAD = 12.0
    SIZE = 13.0
    VARIANTS = ("solid", "outline", "quiet")

    def __init__(self, label: str, variant: str = "solid"):
        if variant not in self.VARIANTS:
            raise ValueError("unknown badge variant %r" % variant)
        self.label = " ".join(str(label).split())
        self.variant = variant

    def intrinsic_width(self, ctx):
        return ctx.face("medium").measure(self.label, self.SIZE) + 2 * self.PAD

    def measure(self, ctx, width):
        return self.HEIGHT

    def paint(self, ctx, x, y, width):
        w = self.intrinsic_width(ctx)
        radius = self.HEIGHT / 2.0
        if self.variant == "solid":
            shape = rect(x, y, w, self.HEIGHT, rx=radius, fill=ctx.ink)
            colour, opacity = ctx.page, 1.0
        elif self.variant == "outline":
            shape = rect(x + 0.75, y + 0.75, w - 1.5, self.HEIGHT - 1.5, rx=radius, stroke=ctx.ink,
                         stroke_opacity=ctx.opacity("line"), stroke_width=1.5)
            colour, opacity = ctx.ink, 1.0
        else:
            shape = rect(x, y, w, self.HEIGHT, rx=radius, fill=ctx.ink, fill_opacity=ctx.opacity("surface"))
            colour, opacity = ctx.ink, ctx.opacity("secondary")
        label, _ = text_run(ctx, ctx.face("medium"), self.label, self.SIZE, x + self.PAD,
                            y + self.HEIGHT / 2.0 + 0.36 * self.SIZE, fill=colour, opacity=opacity)
        return shape + label


class Chips(Node):
    """Badges that wrap onto new lines when they run out of width."""

    def __init__(self, labels, variant: str = "outline", gap: float = 8.0, row_gap: float = 8.0):
        self.badges = [Badge(label, variant) for label in labels]
        self.gap = gap
        self.row_gap = row_gap

    def _rows(self, ctx, width):
        rows = [[]]
        right = 0.0
        for badge in self.badges:
            w = badge.intrinsic_width(ctx)
            if w > width:
                raise LayoutError("a chip is wider than its line: %r" % badge.label[:40])
            if rows[-1] and right + self.gap + w > width:
                rows.append([])
                right = 0.0
            offset = right + self.gap if rows[-1] else 0.0
            rows[-1].append((badge, offset))
            right = offset + w
        return rows

    def measure(self, ctx, width):
        if not self.badges:
            return 0.0
        rows = self._rows(ctx, width)
        return len(rows) * Badge.HEIGHT + (len(rows) - 1) * self.row_gap

    def paint(self, ctx, x, y, width):
        if not self.badges:
            return ""
        out = []
        for row_index, row in enumerate(self._rows(ctx, width)):
            row_y = y + row_index * (Badge.HEIGHT + self.row_gap)
            for badge, offset in row:
                out.append(badge.paint(ctx, x + offset, row_y, width))
        return "".join(out)


class Hairline(Node):
    """A separator: a thin line across the width, with space above and below."""

    def __init__(self, space: float = 16.0):
        self.space = space

    def measure(self, ctx, width):
        return self.space

    def paint(self, ctx, x, y, width):
        line_y = y + self.space / 2.0
        return stroke_path("M%s %s H%s" % (num(x), num(line_y), num(x + width)), ctx.ink,
                           ctx.opacity("hairline"), 1.0)


class Bar(Node):
    """A proportion bar on a faint track. ``opacity`` sets the fill's place in the hierarchy."""

    HEIGHT = 10.0

    def __init__(self, fraction: float, opacity: float = 1.0):
        self.fraction = min(max(float(fraction), 0.0), 1.0)
        self.opacity = opacity

    def measure(self, ctx, width):
        return self.HEIGHT

    def paint(self, ctx, x, y, width):
        out = [rect(x, y, width, self.HEIGHT, rx=5, fill=ctx.ink, fill_opacity=ctx.opacity("surface"))]
        if self.fraction > 0:
            fill_width = max(self.HEIGHT, width * self.fraction)
            out.append(rect(x, y, fill_width, self.HEIGHT, rx=5, fill=ctx.ink, fill_opacity=self.opacity))
        return "".join(out)


class Icon(Node):
    """A stroke icon from the bundled set. Its size is its width."""

    def __init__(self, name: str, size: float = 20.0):
        if name not in ICONS:
            raise ValueError("unknown icon %r; choose one of %s" % (name, ", ".join(sorted(ICONS))))
        self.name = name
        self.size = size

    def intrinsic_width(self, ctx):
        return self.size

    def measure(self, ctx, width):
        return self.size

    def paint(self, ctx, x, y, width):
        return ('<path transform="translate(%s %s) scale(%s)" d="%s" fill="none" stroke="%s" stroke-width="2" '
                'stroke-linecap="round" stroke-linejoin="round"/>'
                % (num(x), num(y), fmt(self.size / 24.0, 4), ICONS[self.name], ctx.ink))


class Logo(Node):
    """A 24-unit glyph filled with ink. Path data is limited to path commands and numbers."""

    def __init__(self, d: str, size: float = 24.0):
        if not _PATH_DATA.fullmatch(d):
            raise LayoutError("logo path data may contain only path commands and numbers")
        self.d = d
        self.size = size

    def intrinsic_width(self, ctx):
        return self.size

    def measure(self, ctx, width):
        return self.size

    def paint(self, ctx, x, y, width):
        return ('<path transform="translate(%s %s) scale(%s)" d="%s" fill="%s"/>'
                % (num(x), num(y), fmt(self.size / 24.0, 4), self.d, ctx.ink))


class Avatar(Node):
    """Initials in a ring. Photographs cannot be drawn into an SVG here, so no image is embedded."""

    def __init__(self, initials: str, size: float = 44.0):
        self.initials = (" ".join(str(initials).split())[:3] or "?").upper()
        self.size = size

    def intrinsic_width(self, ctx):
        return self.size

    def measure(self, ctx, width):
        return self.size

    def paint(self, ctx, x, y, width):
        radius = self.size / 2.0
        ring = circle(x + radius, y + radius, radius - 1.0, stroke=ctx.ink, stroke_opacity=ctx.opacity("line"),
                      stroke_width=2.0)
        size = self.size * 0.36
        label, _ = text_run(ctx, ctx.face("semibold"), self.initials, size, x + radius,
                            y + radius + 0.36 * size, anchor="middle")
        return ring + label


class Status(Node):
    """A dot and a label. ``active`` is a filled dot; ``idle`` is a ring."""

    DOT = 22.0

    def __init__(self, label: str, state: str = "active"):
        if state not in ("active", "idle"):
            raise ValueError("unknown status state %r" % state)
        self.text = Text(label, "label", tone="secondary")
        self.state = state

    def intrinsic_width(self, ctx):
        return self.DOT + self.text.intrinsic_width(ctx)

    def _label_width(self, ctx):
        # A status label is one line. Its natural width plus a sliver keeps float rounding from wrapping it.
        return self.text.intrinsic_width(ctx) + 1.0

    def measure(self, ctx, width):
        return max(self.text.measure(ctx, self._label_width(ctx)), 16.0)

    def paint(self, ctx, x, y, width):
        size, _, line_height, _ = self.text.style(ctx)
        cy = y + size * line_height / 2.0
        if self.state == "active":
            dot = circle(x + 6.0, cy, 5.0, fill=ctx.ink)
        else:
            dot = circle(x + 6.0, cy, 4.5, stroke=ctx.ink, stroke_opacity=ctx.opacity("line"), stroke_width=1.5)
        return dot + self.text.paint(ctx, x + self.DOT, y, self._label_width(ctx))


class Pill(Node):
    """A button drawn as a pill: a label, and an optional arrow. Its drawing is the button; a link around the image is
    what makes it act, so every Pill is placed inside a link.

    ``primary`` is solid ink, ``secondary`` is a quiet fill, ``outline`` is a stroke, ``ghost`` is text with a rule.
    """

    HEIGHT = 40.0
    PAD = 18.0
    SIZE = 15.0
    GAP = 9.0
    ICON = 16.0
    VARIANTS = ("primary", "secondary", "outline", "ghost")

    def __init__(self, label: str, variant: str = "outline", icon: str | None = None):
        if variant not in self.VARIANTS:
            raise ValueError("unknown button variant %r" % variant)
        if icon is not None and icon not in ICONS:
            raise ValueError("unknown icon %r" % icon)
        self.label = " ".join(str(label).split())
        self.variant = variant
        self.icon = icon

    def _label_width(self, ctx):
        return ctx.face("semibold").measure(self.label, self.SIZE)

    def intrinsic_width(self, ctx):
        width = self._label_width(ctx) + 2 * self.PAD
        if self.icon is not None:
            width += self.GAP + self.ICON
        return width

    def measure(self, ctx, width):
        return self.HEIGHT

    def paint(self, ctx, x, y, width):
        w = self.intrinsic_width(ctx)
        radius = self.HEIGHT / 2.0
        if self.variant == "primary":
            shape = rect(x, y, w, self.HEIGHT, rx=radius, fill=ctx.ink)
            colour, opacity = ctx.page, 1.0
        elif self.variant == "secondary":
            shape = rect(x, y, w, self.HEIGHT, rx=radius, fill=ctx.ink, fill_opacity=ctx.opacity("surface"))
            colour, opacity = ctx.ink, 1.0
        elif self.variant == "outline":
            shape = rect(x + 0.75, y + 0.75, w - 1.5, self.HEIGHT - 1.5, rx=radius, stroke=ctx.ink,
                         stroke_opacity=ctx.opacity("muted"), stroke_width=1.5)
            colour, opacity = ctx.ink, 1.0
        else:
            rule = stroke_path("M%s %s H%s" % (num(x + self.PAD), num(y + self.HEIGHT - 4), num(x + w - self.PAD)),
                               ctx.ink, ctx.opacity("line"), 1.0)
            shape = rule
            colour, opacity = ctx.ink, 1.0
        label, _ = text_run(ctx, ctx.face("semibold"), self.label, self.SIZE, x + self.PAD,
                            y + self.HEIGHT / 2.0 + 0.36 * self.SIZE, fill=colour, opacity=opacity)
        icon = ""
        if self.icon is not None:
            scale = self.ICON / 24.0
            icon_x = x + w - self.PAD - self.ICON
            icon_y = y + (self.HEIGHT - self.ICON) / 2.0
            icon = ('<path transform="translate(%s %s) scale(%s)" d="%s" fill="none" stroke="%s" stroke-width="2" '
                    'stroke-linecap="round" stroke-linejoin="round"/>'
                    % (num(icon_x), num(icon_y), fmt(scale, 4), ICONS[self.icon], colour))
        return shape + label + icon


class Frame(Node):
    """A margin around one node, so strokes at the edge of a drawing are not clipped."""

    def __init__(self, node: Node, margin: float = 1.0):
        self.node = node
        self.margin = margin

    def intrinsic_width(self, ctx):
        return self.node.intrinsic_width(ctx) + 2 * self.margin

    def measure(self, ctx, width):
        return self.node.measure(ctx, width - 2 * self.margin) + 2 * self.margin

    def paint(self, ctx, x, y, width):
        return self.node.paint(ctx, x + self.margin, y + self.margin, width - 2 * self.margin)


class Segments(Node):
    """A proportion bar split into segments, each at its own ink opacity. Segments sum to at most 1; the rest is track."""

    HEIGHT = 12.0
    GAP = 3.0

    def __init__(self, parts):
        self.parts = [(min(max(float(fraction), 0.0), 1.0), float(opacity)) for fraction, opacity in parts]

    def measure(self, ctx, width):
        return self.HEIGHT

    def paint(self, ctx, x, y, width):
        out = [rect(x, y, width, self.HEIGHT, rx=self.HEIGHT / 2.0, fill=ctx.ink, fill_opacity=ctx.opacity("surface"))]
        cursor = x
        for fraction, opacity in self.parts:
            span = width * fraction
            if span <= 0:
                continue
            drawn = max(span - self.GAP, 2.0)
            out.append(rect(cursor, y, drawn, self.HEIGHT, rx=self.HEIGHT / 2.0, fill=ctx.ink, fill_opacity=opacity))
            cursor += span
        return "".join(out)


class Lead(Node):
    """A small leading mark (an icon, a swatch or a dot) with text or a block beside it, aligned to the first line."""

    def __init__(self, lead: Node, body: Node, gap: float = 10.0):
        self.lead = lead
        self.body = body
        self.gap = gap

    def _offset(self, ctx):
        return self.lead.intrinsic_width(ctx) + self.gap

    def measure(self, ctx, width):
        return self.body.measure(ctx, max(1.0, width - self._offset(ctx)))

    def paint(self, ctx, x, y, width):
        offset = self._offset(ctx)
        lead_height = self.lead.measure(ctx, self.lead.intrinsic_width(ctx))
        lead_y = y + max(0.0, (self._line_height(ctx) - lead_height) / 2.0)
        return (self.lead.paint(ctx, x, lead_y, self.lead.intrinsic_width(ctx))
                + self.body.paint(ctx, x + offset, y, max(1.0, width - offset)))

    def _line_height(self, ctx):
        return _first_line_height(self.body, ctx)


def _first_line_height(node: Node, ctx: Ctx) -> float:
    """Height of the first line of a node, so a leading mark can sit on the same centre line as the text beside it."""
    if isinstance(node, Text):
        size, _, line_height, _ = node.style(ctx)
        return size * line_height
    if isinstance(node, Stack) and node.children:
        return _first_line_height(node.children[0], ctx)
    if isinstance(node, Row):
        return _first_line_height(node.main, ctx)
    if isinstance(node, Card):
        return _first_line_height(node.body, ctx)
    return 16.0


_LETTER_SKIP = frozenset({"of", "and", "the", "for", "to", "in", "a", "an", "&"})


def initials(name: str) -> str:
    """Up to two capital letters from a name, skipping small words: 'Auric AI Labs' gives 'AA'."""
    words = [w for w in " ".join(str(name).split()).replace("&", " ").split() if w.lower() not in _LETTER_SKIP]
    letters = "".join(word[0] for word in words[:2]).upper()
    return letters or "?"


class Swatch(Node):
    """A small square at one ink opacity, used as a legend key."""

    def __init__(self, opacity: float, size: float = 10.0):
        self.opacity = opacity
        self.size = size

    def intrinsic_width(self, ctx):
        return self.size

    def measure(self, ctx, width):
        return self.size

    def paint(self, ctx, x, y, width):
        return rect(x, y + 1.0, self.size, self.size, rx=3.0, fill=ctx.ink, fill_opacity=self.opacity)


# Card parts, named after their shadcn/ui counterparts so a composition reads the same way.

def CardTitle(value: str) -> Text:
    return Text(value, "title")


def CardDescription(value: str) -> Text:
    return Text(value, "small", tone="secondary")


def CardAction(node: Node) -> Node:
    return node


def CardHeader(title: Node, description: Node | None = None, action: Node | None = None) -> Node:
    main = Stack([title, description], gap=6) if description is not None else title
    return Row(main, action) if action is not None else main


def CardContent(*children: Node, gap: float = 14.0, reveal: bool = False) -> Stack:
    return Stack(list(children), gap=gap, reveal=reveal)


def CardFooter(*children: Node, gap: float = 10.0) -> Stack:
    return Stack(list(children), gap=gap)


def Metric(value: str, label: str) -> Stack:
    return Stack([Text(value, "metric"), Text(label, "label", tone="muted")], gap=4)
