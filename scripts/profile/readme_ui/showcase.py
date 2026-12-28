"""Offline portrait and competition compositions. All display text is outlined."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from math import isfinite
from .editorial import Motion, Plate
from . import svg


def _image(data, x, y, width, height, treatment="original"):
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        mime = "png"
    elif data.startswith(b"\xff\xd8\xff"):
        mime = "jpeg"
    elif data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        mime = "webp"
    elif data[:6] in (b"GIF89a", b"GIF87a"):
        mime = "gif"
    elif data.lstrip().startswith(b"<svg"):
        from .acquire import inspect_image

        inspect_image(data)
        mime = "svg+xml"
    else:
        raise ValueError("Use PNG, JPEG, WebP, SVG or GIF bytes")
    filters = {
        "original": "none",
        "grayscale": "grayscale(1)",
        "monochrome": "grayscale(1) contrast(1.45)",
    }
    if (
        treatment not in filters
        or not all(isfinite(v) for v in (x, y, width, height))
        or min(width, height) <= 0
    ):
        raise ValueError("Invalid asset placement or treatment")
    encoded = base64.b64encode(data).decode("ascii")
    return f'<image x="{x}" y="{y}" width="{width}" height="{height}" preserveAspectRatio="xMidYMid meet" style="filter:{filters[treatment]}" href="data:image/{mime};base64,{encoded}"/>'


@dataclass(frozen=True)
class Sequence:
    letters: float = 0.04
    portrait: float = 0.25
    light: float = 0.12
    captions: float = 1.05

    def __post_init__(self):
        if any(not isfinite(t) or t < 0 for t in vars(self).values()):
            raise ValueError("Invalid cue")


class Stage(Plate):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.frames = {}

    def layer(self, element, name, frames, delay=0, length=1):
        m = self.motion
        if m.style == "static" or not m.duration or not m.intensity:
            self.add(element)
            return
        self.frames[name] = frames
        timing = f"{name} {length*m.duration:.3f}s {m.easing} {delay+m.delay:.3f}s {m.repeat} both"
        self.add(f'<g class="move" style="--motion:{timing}">{element}</g>')

    def finish(self, title, alt):
        doc = super().finish(title, alt)
        if self.frames:
            rules = "".join(
                "@keyframes " + name + "{" + frames + "}"
                for name, frames in self.frames.items()
            )
            doc = doc.replace("</style>", svg.motion(rules) + "</style>", 1)
        return doc

    def group(self, start, *animation):
        body = "".join(self.body[start:])
        del self.body[start:]
        self.layer(body, *animation)


@dataclass(frozen=True)
class PortraitHero:
    name: str
    portrait: bytes
    descriptors: tuple[str, str]
    variant: str = "marquee"
    treatment: str = "original"
    position: tuple[float, float, float] | None = None
    background: str = "halo"
    ink: str = "#ffffff"
    paper: str = "#050505"
    weight: str = "black"
    tracking: float = -0.036
    type_size: float = 240
    baseline: float = 187
    motion: Motion = Motion(duration=1.5)
    sequence: Sequence = Sequence()
    color_reveal: bool = False

    def render(self, theme=None):
        if self.variant not in (
            "marquee",
            "split",
            "poster",
        ) or self.background not in ("halo", "studio", "beam"):
            raise ValueError("Unknown variant or background")
        if (
            not self.name.strip()
            or len(self.descriptors) != 2
            or not all(map(str.strip, self.descriptors))
        ):
            raise ValueError("Provide a name and two captions")
        p = Stage(520, ink=self.ink, paper=self.paper, theme=theme, motion=self.motion)
        q = self.sequence
        strength = self.motion.intensity
        ink, paper = self.ink, self.paper
        cx = 725 if self.variant == "split" else 480
        p.add(
            f'<defs><linearGradient id="fade" x2="0" y2="1"><stop stop-color="{paper}" stop-opacity="0"/><stop offset="1" stop-color="{paper}"/></linearGradient><linearGradient id="shaft"><stop stop-color="{ink}" stop-opacity="0"/><stop offset=".55" stop-color="{ink}" stop-opacity=".16"/><stop offset="1" stop-color="{ink}" stop-opacity="0"/></linearGradient></defs>'
        )
        start = len(p.body)
        if self.background == "halo":
            p.add(
                f'<ellipse cx="{cx}" cy="400" rx="565" ry="374" fill="url(#light)"/><ellipse cx="{cx}" cy="346" rx="310" ry="189" fill="url(#light)"/>'
            )
        elif self.background == "studio":
            p.add(f'<ellipse cx="{cx}" cy="235" rx="410" ry="442" fill="url(#light)"/>')
        else:
            p.add(f'<path d="M330 0h690L550 520H-140Z" fill="url(#shaft)"/>')
        p.group(
            start,
            "bloom",
            f"from{{opacity:.14;transform:translateY({96*strength}px)}}",
            q.light,
            1.45,
        )
        if (
            self.motion.style != "static"
            and self.motion.intensity
            and self.motion.duration
        ):
            p.layer(
                '<path fill="url(#shaft)" d="M-620 520L-280 0H90L-250 520Z"/>',
                "sweep",
                "from{transform:translateX(-180px)}to{transform:translateX(1600px)}",
                q.light,
                1.65,
            )

        # Letter motion is on an outer group, so it never scales the portrait.
        def headline(text, x, y, width, size):
            face = p.theme.face(self.weight)
            run, advance = face.run(text, self.tracking)
            if advance <= 0 or size <= 0:
                raise ValueError("Invalid type metrics")
            s = min(size, width / advance)
            start = len(p.body)
            for i, (gid, pos) in enumerate(run):
                if not gid:
                    raise ValueError("Missing name glyph")
                key = f"headline{gid}"
                p.defs[key] = face.glyph_d(gid)
                letter = f'<use href="#{key}" fill="{ink}" transform="translate({x+s*pos:.3f} {y}) scale({s:.5f})"/>'
                p.layer(
                    letter,
                    "letter",
                    f"from{{opacity:.12;transform:translate({-18*strength}px,{70*strength}px)}}",
                    i * q.letters,
                    0.84,
                )
            p.group(
                start,
                "shutter",
                "from{clip-path:inset(0 0 88% 0)}to{clip-path:inset(0)}",
                0,
                1,
            )

        if self.variant == "split":
            first, _, last = self.name.partition(" ")
            headline(first, 20, 199, 552, 162)
            if last:
                headline(last, 20, 345, 515, 184)
            default = (385, 5, 671)
        elif self.variant == "poster":
            for yy in (144, 295, 446):
                p.type(
                    self.name,
                    15,
                    yy,
                    self.type_size,
                    927,
                    outline=True,
                    alpha=0.34,
                    track=self.tracking,
                )
            default = (179, -7, 602)
        else:
            headline(self.name, 14, self.baseline, 930, self.type_size)
            default = (209, 88, 542)
        x, y, w = self.position or default
        subject = _image(self.portrait, x, y, w, w, self.treatment)
        if self.color_reveal and self.treatment == "original":
            p.layer(
                subject,
                "process",
                "from{filter:grayscale(1)}to{filter:grayscale(0)}",
                q.portrait,
                1.3,
            )
            subject = p.body.pop()
        p.layer(
            subject,
            "arrival",
            f"from{{transform:translateY({42*strength}px);opacity:.42}}",
            q.portrait,
            1.1,
        )
        p.add(svg.rect(0, 420, 960, 100, fill="url(#fade)", opacity=0.86))
        if self.variant == "poster":
            headline(self.name, 32, 446, 894, 165)
        start = len(p.body)
        for i, caption in enumerate(self.descriptors):
            if self.variant == "split":
                p.type(caption, 34, 421 + 48 * i, 34, 475, weight="semibold")
            else:
                p.type(
                    caption,
                    925 if i else 32,
                    492 if self.variant == "poster" else 468,
                    34,
                    306,
                    weight="semibold",
                    right=bool(i),
                )
        p.group(
            start,
            "captions",
            f"from{{opacity:.05;transform:translateY({16*strength}px)}}",
            q.captions,
            0.73,
        )
        return p.finish(self.name, " · ".join(self.descriptors))


@dataclass(frozen=True)
class CompetitionCard:
    event: str
    edition: str
    rank: int
    entries: int
    medal: bytes
    score: str
    award: str = "Gold medal"
    motion: Motion = Motion(duration=1.35)
    ink: str = "#ffffff"
    paper: str = "#080808"
    treatment: str = "original"

    def render(self, theme=None):
        if not 1 <= self.rank <= self.entries:
            raise ValueError("Rank outside leaderboard")
        p = Stage(380, theme=theme, motion=self.motion, ink=self.ink, paper=self.paper)
        p.light(755, 240, 350, 368)
        p.type(self.event, 34, 60, 40, 592, track=-0.035)
        p.type(self.edition, 36, 105, 29, 535, weight="medium", alpha=0.84)
        p.type(f"#{self.rank}", 25, 269, 190, 344, track=-0.015, stagger=True)
        p.type(f"of {self.entries:,}", 387, 228, 42, 213, weight="semibold")
        p.type("worldwide", 391, 268, 28, 220, weight="medium", alpha=0.84)
        p.add(
            svg.stroke_path(
                "M36 301H600",
                p.ink,
                0.46,
                2,
                path_length=True,
                style="stroke-dasharray:1",
            ),
            "trace",
            0.3,
        )
        p.type(self.award, 36, 349, 32, 257, weight="semibold")
        p.type(self.score, 600, 349, 32, 280, weight="semibold", right=True)
        p.layer(
            _image(self.medal, 634, -12, 278, 363, self.treatment),
            "drop",
            f"from{{opacity:.24;transform:translateY({-110*self.motion.intensity}px)}}",
            0.16,
            1.22,
        )
        return p.finish(
            self.event,
            f"{self.edition} · #{self.rank} of {self.entries:,} · {self.award} · {self.score}",
        )


@dataclass(frozen=True)
class RankingCard:
    """Chronological labels, ranks and published recognition bands."""

    title: str
    results: tuple[tuple[str, int, str], ...]
    motion: Motion = Motion()
    ink: str = "#ffffff"
    paper: str = "#080808"

    def render(self, theme=None):
        if not 2 <= len(self.results) <= 6 or any(
            rank < 1 for _, rank, _ in self.results
        ):
            raise ValueError("Supply two to six positive ranks")
        p = Stage(262, theme=theme, motion=self.motion, ink=self.ink, paper=self.paper)
        p.light(880, 320, 530, 330)
        p.type(self.title, 33, 52, 34, 890, weight="semibold")
        pitch = 920 / len(self.results)
        p.add(
            svg.stroke_path(
                f"M{20+pitch/2} 88h{920-pitch}",
                p.ink,
                0.5,
                2,
                path_length=True,
                style="stroke-dasharray:1",
            ),
            "trace",
        )
        for i, (edition, rank, band) in enumerate(self.results):
            center = 20 + (i + 0.5) * pitch
            start = len(p.body)
            p.add(svg.circle(center, 88, 7, fill=p.ink))
            for text, y, size, weight in [
                (edition, 133, 29, "medium"),
                (f"#{rank}", 191, 53, "black"),
                (band, 233, 26, "semibold"),
            ]:
                limit = pitch - 14
                p.type(
                    text,
                    center - min(limit, p.theme.face(weight).measure(text, size)) / 2,
                    y,
                    size,
                    limit,
                    weight=weight,
                )
            p.group(
                start,
                "step",
                "from{opacity:.15;transform:translateY(12px)}",
                0.14 * i,
                0.75,
            )
        return p.finish(
            self.title, ", ".join(f"{e} #{r} {b}" for e, r, b in self.results)
        )


@dataclass(frozen=True)
class BrandCard:
    label: str
    title: str
    detail: str
    asset: bytes
    motion: Motion = Motion()
    treatment: str = "original"
    plate: str = "#ffffff"
    width: int = 196

    def render(self, theme=None):
        if not 150 <= self.width <= 340:
            raise ValueError("Invalid logo width")
        p = Stage(208, theme=theme, motion=self.motion)
        p.light(920, 260, 580, 315)
        start = len(p.body)
        if self.plate not in ("#ffffff", "#080808"):
            raise ValueError("Choose a light or dark logo plate")
        p.add(svg.rect(16, 16, self.width, 176, rx=16, fill=self.plate))
        p.add(_image(self.asset, 24, 24, self.width - 16, 160, self.treatment))
        p.group(
            start, "brand", "from{opacity:.15;transform:translateX(-25px)}", 0.09, 0.8
        )
        x = self.width + 43
        p.type(self.label, x, 58, 28, 920 - x, weight="semibold", alpha=0.87)
        p.type(self.title, x, 122, 52, 920 - x, track=-0.028, stagger=True)
        p.type(self.detail, x, 174, 30, 920 - x, weight="medium")
        return p.finish(self.title, self.label + " · " + self.detail)


@dataclass(frozen=True)
class CompetitionHistory:
    records: tuple

    @property
    def best(self):
        return min(self.records, key=lambda row: row["rank"])

    def describe(self, row):
        parts = [row["edition"], "#" + format(row["rank"], ",")]
        if "entries" in row:
            parts[-1] += f" of {row['entries']:,}"
        for key in ("medal", "band", "score"):
            if key in row:
                parts.append(str(row[key]) + (" / 100" if key == "score" else ""))
        return " · ".join(parts)


@dataclass(frozen=True)
class AchievementTimeline:
    history: CompetitionHistory
    title: str = "Orchestrate"

    def card(self, **options):
        import calendar

        rows = self.history.records[-6:]
        years = {r["edition"][:4] for r in rows}

        def month(r):
            n = int(r["edition"][-2:])
            return (
                calendar.month_name[n]
                if len(years) == 1
                else calendar.month_abbr[n] + " " + r["edition"][2:4]
            )

        return RankingCard(
            self.title + ("  /  " + rows[-1]["edition"][:4] if len(years) == 1 else ""),
            tuple(
                (month(r), r["rank"], r.get("band") or r.get("medal") or "Final")
                for r in rows
            ),
            **options,
        )

    def render(self, theme=None, **options):
        return self.card(**options).render(theme)


@dataclass(frozen=True)
class MedalCard:
    record: dict
    asset: bytes
    event: str = "HackerRank Orchestrate"

    def render(self, theme=None, **options):
        import calendar

        r = self.record
        title = calendar.month_name[int(r["edition"][-2:])] + " " + r["edition"][:4]
        award = " · ".join(str(r[k]) for k in ("medal", "band") if k in r)
        return CompetitionCard(
            self.event,
            title,
            r["rank"],
            r["entries"],
            self.asset,
            str(r["score"]) + " / 100" if "score" in r else "Final",
            award,
            **options,
        ).render(theme)


@dataclass(frozen=True)
class SkillBadge:
    record: dict
    asset: bytes

    def render(self, theme=None, **options):
        r = self.record
        title = f"{r['stars']}-Star " + r.get("medal", "") + " · " + r["name"]
        return BrandCard(
            "HackerRank", title, "Verified skill badge", self.asset, **options
        ).render(theme)


@dataclass(frozen=True)
class CertificationCard:
    record: dict
    asset: bytes

    def render(self, theme=None, **options):
        return BrandCard(
            "HackerRank",
            self.record["name"],
            "Skills certification",
            self.asset,
            **options,
        ).render(theme)


@dataclass(frozen=True)
class ProfileStatistics:
    history: CompetitionHistory
    certifications: int

    def render(self, theme=None, **options):
        p = Stage(170, theme=theme, **options)
        p.light(880, 320, 530, 330)
        fields = [
            ("Personal best", "#" + str(self.history.best["rank"])),
            ("Editions", str(len(self.history.records))),
            ("Certificates", str(self.certifications)),
        ]
        for i, (label, value) in enumerate(fields):
            x = 34 + 320 * i
            p.type(label, x, 53, 29, 260, weight="medium")
            p.type(value, x, 133, 76, 256, stagger=True)
            if i:
                p.add(svg.stroke_path(f"M{320*i} 32v106", p.ink, 0.28, 2))
        return p.finish(
            "Orchestrate and skills", ", ".join(k + " " + v for k, v in fields)
        )
