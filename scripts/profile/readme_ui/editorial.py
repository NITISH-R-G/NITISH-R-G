"""Composable, self-contained SVG plates for image-row and other Markdown hosts."""

from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from math import isfinite
from . import svg
from .tokens import load_theme


@dataclass(frozen=True)
class Motion:
    duration: float = 1.15
    delay: float = 0
    easing: str = "cubic-bezier(.18,.8,.2,1)"
    repeat: int = 1
    intensity: float = 1
    style: str = "lift"

    def __post_init__(self):
        if (
            not all(
                isfinite(v) and v >= 0
                for v in (self.duration, self.delay, self.intensity)
            )
            or not isinstance(self.repeat, int)
            or self.repeat < 1
        ):
            raise ValueError("Invalid motion timing")
        if self.style not in ("lift", "fade", "wipe", "static") or not re.fullmatch(
            r"linear|ease(?:-in|-out|-in-out)?|cubic-bezier\([-0-9., ]+\)", self.easing
        ):
            raise ValueError("Invalid motion style or easing")


class Plate:
    width = 960

    def __init__(
        self,
        height,
        *,
        theme=None,
        ink="#ffffff",
        paper="#080808",
        motion=Motion(),
        density=1,
    ):
        if (
            not all(re.fullmatch("#[0-9a-fA-F]{6}", c) for c in (ink, paper))
            or not 0.75 <= density <= 1.25
        ):
            raise ValueError(
                "Use six digit hex colours and density between .75 and 1.25"
            )
        self.h, self.theme, self.ink, self.paper, self.motion, self.density = (
            height,
            theme or load_theme(),
            ink,
            paper,
            motion,
            density,
        )
        self.defs = {}
        self.body = []
        self.add(
            f'<defs><clipPath id="frame"><rect width="960" height="{height}" rx="24"/></clipPath><radialGradient id="light"><stop stop-color="{ink}" stop-opacity=".42"/><stop offset="1" stop-color="{ink}" stop-opacity="0"/></radialGradient></defs>'
        )
        self.add(svg.rect(0, 0, 960, height, fill=paper))

    def add(self, element, effect=None, delay=0):
        m = self.motion
        if effect and m.style != "static" and m.duration and m.intensity:
            if effect == "enter":
                effect = m.style
            if effect not in (
                "lift",
                "fade",
                "wipe",
                "grow",
                "trace",
                "drift",
                "focus",
            ):
                raise ValueError(effect)
            element = f'<g class="move" style="--motion:{effect} {m.duration}s {m.easing} {m.delay+delay:.3f}s {m.repeat} both">{element}</g>'
        self.body.append(element)

    def light(self, x, y, w, h):
        self.add(
            f'<ellipse cx="{x}" cy="{y}" rx="{w}" ry="{h}" fill="url(#light)"/>',
            "drift",
        )

    def type(
        self,
        text,
        x,
        y,
        size,
        limit,
        *,
        weight="black",
        alpha=1,
        track=0,
        stagger=False,
        outline=False,
        delay=0,
        right=False,
    ):
        face = self.theme.face(weight)
        run, width = face.run(text, track)
        size = min(size, limit / max(0.001, width))
        if right:
            x -= size * width
        paint = (
            f'fill="none" stroke="{self.ink}" stroke-width=".008"'
            if outline
            else f'fill="{self.ink}"'
        )
        parts = []
        for i, (gid, pos) in enumerate(run):
            if not gid:
                raise ValueError(f"Missing glyph in {text}")
            key = f"{weight}{gid}"
            self.defs[key] = face.glyph_d(gid)
            parts.append(f'<use href="#{key}" x="{pos:.5f}"/>')
        for i, part in enumerate(parts if stagger else ["".join(parts)]):
            self.add(
                f'<g opacity="{alpha}" {paint} transform="translate({x} {y}) scale({size})">{part}</g>',
                "enter" if stagger else None,
                delay + i * 0.034,
            )

    def photo(self, png, x, y, size, clip=None):
        if not png.startswith(b"\x89PNG\r\n\x1a\n") or (
            clip and not re.fullmatch("[MmLlHhVvCcQqZz0-9., -]+", clip)
        ):
            raise ValueError("Expected PNG and optional SVG silhouette path")
        shape = f'<path d="{clip}"/>' if clip else '<circle cx="230" cy="230" r="229"/>'
        self.add(
            f'<defs><clipPath id="portrait">{shape}</clipPath></defs><g transform="translate({x} {y}) scale({size/460})"><image clip-path="url(#portrait)" style="filter:grayscale(1)" width="460" height="460" href="data:image/png;base64,{base64.b64encode(png).decode()}"/></g>',
            "focus",
        )

    def finish(self, title, alt):
        d = self.motion.intensity
        css = """.move{animation:var(--motion)}@keyframes lift{from{opacity:.25;transform:translateY(%gpx)}}
        @keyframes fade{from{opacity:.2}}
        @keyframes wipe{from{clip-path:inset(0 100%% 0 0)}to{clip-path:inset(0)}}
        @keyframes grow{from{transform:scaleY(.03)}}
        @keyframes trace{from{stroke-dashoffset:1}to{stroke-dashoffset:0}}
        @keyframes drift{from{transform:translateX(%gpx);opacity:.2}}
        @keyframes focus{from{transform:translateY(%gpx);opacity:.45}}""" % (
            19 * d,
            -210 * d,
            18 * d,
        )
        return svg.document(
            960,
            self.h,
            '<g clip-path="url(#frame)">' + "".join(self.body) + "</g>",
            title=title,
            desc=alt,
            css=svg.motion(css) if self.motion.style != "static" else "",
            defs=self.defs,
        )


def cover(
    name, role, caption, png, *, clip=None, variant="overlap", aperture=False, **options
):
    p = Plate(510, **options)
    p.light(480, 520, 620, 440)
    if variant == "split":
        p.photo(png, 506, 30, 450)
        p.type(name, 32, 246, 126, 465, stagger=True)
        p.type(role, 36, 313, 34, 452, weight="semibold")
        p.type(caption, 36, 368, 24, 454, weight="medium")
    elif variant == "seal":
        p.type(name, 20, 251, 230, 916, outline=True)
        p.photo(png, 310, 16, 340)
        p.type(role, 100, 418, 44, 760, stagger=True)
        p.type(caption, 103, 468, 27, 750, weight="medium")
    elif variant == "overlap":
        if aperture:
            for i, radius in enumerate((157, 174, 202, 244, 302)):
                p.add(
                    svg.stroke_path(
                        f"M{480-radius} 293a{radius} {radius} 0 1 1 {2*radius} 0a{radius} {radius} 0 1 1 -{2*radius} 0",
                        p.ink,
                        0.32 - i * 0.06,
                        1.3,
                        path_length=True,
                        style="stroke-dasharray:1",
                    ),
                    "trace",
                    0.12 * i,
                )
        p.type(name, 30, 184, 240, 895, stagger=True, track=-0.046)
        p.photo(png, 198, 6, 564, clip)
        p.add(
            f'<defs><linearGradient id="shade" x2="0" y2="1"><stop stop-color="{p.paper}" stop-opacity="0"/><stop offset="1" stop-color="{p.paper}"/></linearGradient></defs>'
            + svg.rect(0, 365, 960, 145, fill="url(#shade)")
        )
        p.type(role, 35, 467, 37, 402, weight="semibold")
        p.type(caption, 922, 467, 37, 402, weight="semibold", right=True)
    else:
        raise ValueError(variant)
    return p.finish(name, role + " · " + caption)


# Each small diagram has its own local 64-unit coordinate space.
SYMBOLS = {
    "voice": "M4 28v8M13 18v28M22 7v50M31 22v20M40 12v40M49 20v24M58 29v6",
    "search": "M42 42l17 17M48 27a21 21 0 1 1 -42 0a21 21 0 1 1 42 0",
    "highlight": "M16 2h32v60H16Z M21 12h22M21 20h12M10 28h44v16H10Z M29 55h6",
    "document": "M12 4h30l10 10v46H12ZM21 24h22M21 33h15M21 42h18",
    "compare": "M2 18h22v28H2ZM40 18h22v28H40ZM32 8v48",
    "edit": "M7 55l5-16L46 5l12 12-34 34ZM38 13l12 12M28 58h29",
    "battery": "M4 16h50v32H4ZM57 26h4v12h-4M32 20L22 33h12l-7 11",
    "route": "M3 48h13Q29 48 29 34V24Q29 12 42 12h17l-8-8M59 12l-8 8M30 33q0 15 15 15h14l-8-8M59 48l-8 8",
    "check": "M60 32a28 28 0 1 1-56 0a28 28 0 1 1 56 0M17 31l11 11 20-21",
}


def strip(
    label,
    title,
    detail,
    *,
    variant="record",
    steps=(),
    symbols=(),
    comparison=(),
    **options,
):
    p = Plate(round(192 / options.get("density", 1)), **options)
    y = p.h / 2
    if variant == "record":
        p.light(950, 0, 470, 260)
        p.type(label, 35, y + 20, 78, 288, stagger=True)
        p.type(title, 382, y - 2, 42, 542)
        p.type(detail, 382, y + 47, 30, 538, weight="medium", alpha=0.82)
        p.add(
            svg.stroke_path(
                f"M365 24l-30 {p.h-48}",
                p.ink,
                0.45,
                2,
                path_length=True,
                style="stroke-dasharray:1",
            ),
            "trace",
        )
    elif variant in ("feature", "flow"):
        p.light(810, 240, 410, 330)
        limit = 535 if steps or comparison else 885
        p.type(label, 36, y - 42, 28, limit, weight="semibold", track=0.07, alpha=0.86)
        p.type(title, 33, y + 19, 57, limit, stagger=True, track=-0.035)
        p.type(detail, 36, y + 64, 30, limit, weight="medium")
        if comparison:
            if len(comparison) != 2 or steps:
                raise ValueError("Supply two percentages instead of stages")
            for i, (key, value) in enumerate(comparison):
                if not 0 <= value <= 100:
                    raise ValueError("Expected a percentage")
                top = y - 62 + 72 * i
                p.type(key, 610, top + 20, 26, 178, weight="semibold")
                p.type(f"{value:g}%", 923, top + 20, 30, 128, right=True)
                p.add(svg.rect(610, top + 34, 313, 11, fill=p.ink, opacity=0.18))
                p.add(
                    svg.rect(610, top + 34, value * 3.13, 11, fill=p.ink),
                    "wipe",
                    i * 0.2,
                )
        if steps:
            if len(steps) != 3:
                raise ValueError("Supply three stages")
            if symbols and len(symbols) != 3:
                raise ValueError("Supply three symbols")
            for i, step in enumerate(steps):
                x = 642 + i * 119
                if symbols:
                    line = svg.stroke_path(
                        SYMBOLS[symbols[i]],
                        p.ink,
                        1,
                        4,
                        path_length=True,
                        style="stroke-dasharray:1;stroke-linejoin:round;stroke-linecap:round",
                    )
                    p.add(
                        f'<g transform="translate({x-32} {y-46})">{line}</g>',
                        "trace",
                        0.2 * i,
                    )
                else:
                    p.add(
                        svg.circle(x, y - 14, 31 - i * 7, stroke=p.ink, stroke_width=2)
                        + svg.circle(x, y - 14, 6 + i * 3, fill=p.ink),
                        "enter",
                        0.18 * i,
                    )
                if i < 2:
                    p.add(
                        svg.stroke_path(
                            f"M{x+36} {y-14}h52l-9 -7m9 7l-9 7",
                            p.ink,
                            0.8,
                            2,
                            path_length=True,
                            style="stroke-dasharray:1",
                        ),
                        "trace",
                        0.18 * i,
                    )
                p.type(
                    step,
                    x - min(53, p.theme.face("semibold").measure(step, 26) / 2),
                    y + 54,
                    26,
                    106,
                    weight="semibold",
                )
    else:
        raise ValueError(variant)
    return p.finish(
        title,
        " · ".join([label, detail, *steps, *(f"{k} {v:g}%" for k, v in comparison)]),
    )


def history(weeks, title, metric, *, variant="ridge", updated=None, **options):
    totals = list(map(sum, weeks))
    if not totals or min(totals) < 0:
        raise ValueError("Expected nonnegative weekly totals")
    p = Plate(342, **options)
    p.light(720, 380, 580, 330)
    p.type(metric, 30, 94, 92, 380, stagger=True)
    p.type(title, 925, 85, 34, 500, right=True, weight="semibold")
    if updated:
        p.type(
            "Updated " + updated,
            925,
            118,
            24,
            515,
            right=True,
            weight="medium",
            alpha=0.78,
        )
    pitch = 888 / len(totals)
    for i, n in enumerate(totals):
        x = 36 + pitch * i
        h = n / max(1, max(totals)) * 174
        if variant == "ridge":
            shape = svg.path(f"M{x} 304v-{h}l{pitch*.76} -5V299Z", p.ink) if n else ""
        elif variant == "bars":
            shape = svg.rect(x, 304 - h, pitch * 0.75, h, fill=p.ink)
        else:
            raise ValueError(variant)
        p.add(svg.rect(x, 307, pitch * 0.76, 2, fill=p.ink, opacity=0.4))
        p.add(f'<g transform="translate(0 -304)">{shape}</g>', "grow", i * 0.012)
        p.body[-1] = '<g transform="translate(0 304)">' + p.body[-1] + "</g>"
    return p.finish(
        title, metric + ". Weekly totals, oldest first: " + ", ".join(map(str, totals))
    )


def logo(title, path, *, ink="#ffffff", paper="#080808", motion=Motion()):
    """A single trusted 24-unit brand outline. Link the image in the host."""
    if not re.fullmatch(r"[MmLlHhVvCcQqZzSsTtAaEe0-9.,+ -]+", path):
        raise ValueError("Invalid logo path")
    plate = Plate(960, ink=ink, paper=paper, motion=motion)
    plate.body[0] = plate.body[0].replace('rx="24"', 'rx="214"')
    plate.add(
        f'<g transform="translate(204 204) scale(23)">{svg.path(path,ink)}</g>', "enter"
    )
    return plate.finish(title, title)


def heatmap(weeks, first_day, last_day, **options):
    """Draw a Sunday-first calendar. Partial-week padding is left blank."""
    from datetime import date
    from math import sqrt

    first, last = map(date.fromisoformat, (first_day, last_day))
    offset = (first.weekday() + 1) % 7
    length = (last - first).days + 1
    if (
        length < 1
        or len(weeks) != (length + offset + 6) // 7
        or any(len(w) != 7 for w in weeks)
    ):
        raise ValueError("Inconsistent calendar dates")
    p = Plate(232, **options)
    p.light(700, 310, 520, 280)
    p.type("Daily contributions", 34, 56, 36, 427, weight="semibold")
    p.type(
        first_day + "  /  " + last_day, 924, 54, 26, 439, weight="medium", right=True
    )
    pitch = min(18, 888 / len(weeks))
    maximum = max(1, max(map(max, weeks)))
    for i, week in enumerate(weeks):
        cells = []
        for j, n in enumerate(week):
            if type(n) is not int or n < 0:
                raise ValueError("Invalid daily count")
            if 0 <= 7 * i + j - offset < length:
                opacity = 0.10 if not n else 0.30 + 0.70 * sqrt(n / maximum)
                cells.append(
                    svg.rect(
                        36 + pitch * i,
                        84 + pitch * j,
                        pitch - 3,
                        pitch - 3,
                        fill=p.ink,
                        opacity=round(opacity, 3),
                    )
                )
        p.add("<g>" + "".join(cells) + "</g>", "fade", i * 0.012)
    return p.finish(
        "Daily contributions",
        "Sunday first. Stronger contrast indicates more contributions.",
    )
