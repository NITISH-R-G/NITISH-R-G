"""Family F (education and certifications), family G (statistics), family H (skills) and family I (open source)."""

from __future__ import annotations

from ..layout import (Avatar, Card, CardContent, Chips, Grid, Hairline, Icon, Lead, Metric, Node, Pill, Row, Segments,
                      Stack, Swatch, Text, initials)
from ..markdown import fence, html_text
from ..registry import Component, Drawing, Rendered, register
from ..schema import Https, Int, ListOf, Obj, Str
from ..skyline import skyline
from ..svg import num, rect, stroke_path

# ---------- Family F: education and certifications ----------


def _education(props, variant, options):
    rows = []
    for item in props["items"]:
        parts = [Text(item["period"], "label", tone="muted"), Text(item["institution"], "heading"),
                 Text(item["degree"], "small", tone="secondary")]
        if item.get("detail"):
            parts.append(Text(item["detail"], "small", tone="muted"))
        rows.append(Row(Stack(parts, gap=3.0), Avatar(initials(item["institution"]), size=40.0), gap=16.0))
    items = []
    for index, row in enumerate(rows):
        if index:
            items.append(Hairline(space=14.0))
        items.append(row)
    node = Card(CardContent(*items, gap=0.0, reveal=True), variant="plain", padding=8)
    desc = "Education. " + " ".join("%s, %s, %s." % (i["institution"], i["degree"], i["period"])
                                   for i in props["items"])
    return Rendered(node=node, title="Education", desc=desc)


register(Component(
    name="education-list", family="F", kind="svg",
    summary="Education entries: institution, degree and period, with an optional detail line. Each institution has a "
            "logo slot that shows initials until a logo is supplied.",
    props={"items": ListOf(Obj({
        "institution": Str(max_len=120),
        "degree": Str(max_len=160),
        "period": Str(max_len=40),
        "detail": Str(max_len=200, required=False),
    }), minimum=1, maximum=8)},
    animations=("none", "stagger-reveal"),
    render=_education,
    example={"items": [{"institution": "Example University", "degree": "BSc Computer Science",
                        "period": "2019 to 2022", "detail": "Dean's list, two years"}]},
))


def _certifications(props, variant, options):
    drawings, parts = [], []
    for index, item in enumerate(props["items"]):
        tail = " · ".join(part for part in (item["issuer"], item.get("year")) if part)
        lines = [Text(item["name"], "heading")]
        if tail:
            lines.append(Text(tail, "small", tone="secondary"))
        if item.get("url"):
            body = Row(Stack(lines, gap=3.0), Pill("Credential", variant="ghost", icon="arrow"), gap=16.0)
        else:
            body = Stack(lines, gap=3.0)
        description = "Certification: %s%s." % (item["name"], (", " + tail) if tail else "")
        if item.get("url"):
            description += " Opens the credential."
        drawings.append(Drawing(node=Card(body, variant="outline", padding=18), title=item["name"],
                                desc=description))
        marker = "{{drawing:%d}}" % index
        if item.get("url"):
            marker = '<a href="%s">%s</a>' % (html_text(item["url"]), marker)
        parts.append(marker)
    return Rendered(markdown="\n\n".join(parts), drawings=drawings)


register(Component(
    name="certification-list", family="F", kind="markdown",
    summary="Certifications as cards, each with issuer and year. A card with a url links to the credential.",
    props={"items": ListOf(Obj({
        "name": Str(max_len=140),
        "issuer": Str(max_len=120),
        "year": Str(max_len=4, pattern=r"\d{4}", required=False),
        "url": Https(required=False),
    }), minimum=1, maximum=12)},
    render=_certifications,
    example={"items": [{"name": "Example Cloud Practitioner", "issuer": "Example Cloud", "year": "2025",
                        "url": "https://example.com/"}]},
))


# ---------- Family G: statistics and analytics ----------


class BarChart(Node):
    """One bar per value, scaled to the peak. The baseline can draw in under draw-axis motion."""

    HEIGHT = 120.0

    def __init__(self, values, draw=False):
        self.values = list(values)
        self.draw = draw

    def measure(self, ctx, width):
        return self.HEIGHT

    def paint(self, ctx, x, y, width):
        values = self.values
        peak = max(values) or 1
        gap = 2.0
        bar_w = max(1.0, (width - gap * (len(values) - 1)) / len(values))
        base = y + self.HEIGHT
        out = []
        for index, value in enumerate(values):
            if value <= 0:
                continue
            height = max(2.0, value / peak * self.HEIGHT)
            opacity = 1.0 if value == peak else 0.6
            out.append(rect(x + index * (bar_w + gap), base - height, bar_w, height, fill=ctx.ink,
                            fill_opacity=opacity))
        out.append(stroke_path("M%s %s H%s" % (num(x), num(base), num(x + width)), ctx.ink,
                               ctx.opacity("line"), 1.0, cls="draw" if self.draw else None,
                               path_length=self.draw))
        return "".join(out)


def _metrics(props, variant, options):
    columns = 3 if variant == "three-column" else 2
    cells = [Metric(item["value"], item["label"]) for item in props["metrics"]]
    # The variant names the most columns. A narrow canvas uses fewer rather than failing on a long label.
    node = Card(Grid(cells, columns="auto", max_columns=columns, gap_x=20.0, gap_y=24.0), variant="plain", padding=8)
    desc = "Metrics: " + "; ".join("%s, %s" % (m["value"], m["label"]) for m in props["metrics"]) + "."
    return Rendered(node=node, title="Metrics", desc=desc)


register(Component(
    name="metric-grid", family="G", kind="svg",
    summary="A grid of headline numbers, each with a label. Use only figures that a source supports.",
    props={"metrics": ListOf(Obj({"value": Str(max_len=12), "label": Str(max_len=40)}), minimum=1, maximum=6)},
    variants=("two-column", "three-column"),
    render=_metrics,
    example={"metrics": [{"value": "12", "label": "Projects shipped"}, {"value": "4", "label": "Packages"},
                         {"value": "1,840", "label": "Tests written"}, {"value": "3", "label": "Talks given"}]},
))


def _skyline(props, variant, options):
    stl, _ = skyline(props["weeks"]).to_ascii()
    parts = []
    if props.get("caption"):
        parts.append(html_text(props["caption"]))
    parts.append(fence("stl", stl))
    return Rendered(markdown="\n\n".join(parts))


register(Component(
    name="activity-skyline", family="G", kind="markdown", dynamic=("weeks",),
    summary="A 3D skyline of weekly activity. Columns are weeks, rows are weekdays, heights follow the square root of "
            "each day's count. GitHub renders it as an interactive STL viewer; other renderers show the source.",
    props={
        "weeks": ListOf(ListOf(Int(minimum=0, maximum=100000), minimum=7, maximum=7), minimum=1, maximum=60),
        "caption": Str(max_len=240, required=False),
    },
    render=_skyline,
    example={"caption": "Example activity, one column per week.",
             "weeks": [[0, 1, 3, 2, 0, 4, 1]] * 8},
))


def _chart(props, variant, options):
    series = props["series"]
    items = [Text(props["label"], "label", tone="muted"),
             BarChart(series, draw=options.animation == "draw-axis")]
    if props.get("caption"):
        items.append(Text(props["caption"], "small", tone="secondary"))
    node = Card(CardContent(*items, gap=12.0, reveal=True), variant="plain", padding=8)
    desc = "%s: %d values, peak %d, total %d." % (props["label"], len(series), max(series), sum(series))
    return Rendered(node=node, title=props["label"], desc=desc)


register(Component(
    name="activity-chart", family="G", kind="svg",
    summary="A bar chart of one value per period, scaled to the peak.",
    props={
        "label": Str(max_len=60),
        "series": ListOf(Int(minimum=0, maximum=100000), minimum=1, maximum=104),
        "caption": Str(max_len=200, required=False),
    },
    animations=("none", "draw-axis"),
    render=_chart,
    example={"label": "Contributions per week", "series": [2, 5, 9, 4, 0, 7, 12, 6, 3, 8],
             "caption": "Oldest week on the left."},
))

# ---------- Family H: skills ----------

SHADES = (1.0, 0.78, 0.6, 0.45, 0.32, 0.22, 0.14, 0.1)


def _languages_check(props):
    total = sum(item["share"] for item in props["languages"])
    if total > 100.5:
        return [("/languages", "shares add up to %d; they must not exceed 100" % total)]
    return []


def _languages(props, variant, options):
    languages = props["languages"]
    shade = [SHADES[min(index, len(SHADES) - 1)] for index in range(len(languages))]
    bar = Segments([(item["share"] / 100.0, shade[index]) for index, item in enumerate(languages)])
    cells = []
    for index, item in enumerate(languages):
        cells.append(Row(Lead(Swatch(shade[index], 10.0), Text(item["name"], "body", tone="text"), gap=10.0),
                         Text("%d%%" % item["share"], "body", tone="muted"), gap=12.0))
    node = Card(CardContent(bar, Grid(cells, columns=2, gap_x=28.0, gap_y=14.0), gap=18.0, reveal=True),
                variant="plain", padding=8)
    desc = "Languages by share: " + "; ".join("%s %d%%" % (i["name"], i["share"]) for i in languages) + "."
    return Rendered(node=node, title="Languages", desc=desc)


register(Component(
    name="language-distribution", family="H", kind="svg", dynamic=("languages",),
    summary="Language shares as one segmented bar with a legend. The shares must not add up to more than 100.",
    props={"languages": ListOf(Obj({"name": Str(max_len=32), "share": Int(minimum=0, maximum=100)}),
                               minimum=1, maximum=8)},
    animations=("none", "stagger-reveal"),
    render=_languages,
    check=_languages_check,
    example={"languages": [{"name": "Python", "share": 60}, {"name": "SQL", "share": 25},
                           {"name": "TypeScript", "share": 15}]},
))


def _technologies(props, variant, options):
    groups = [Stack([Text(group["title"], "label", tone="muted"), Chips(group["items"], "quiet")], gap=10.0)
              for group in props["groups"]]
    items = []
    for index, group in enumerate(groups):
        if index:
            items.append(Hairline(16.0))
        items.append(group)
    node = Card(CardContent(*items, gap=14.0, reveal=True), variant="plain", padding=8)
    desc = "Technologies. " + " ".join(
        "%s: %s." % (group["title"], ", ".join(group["items"])) for group in props["groups"])
    return Rendered(node=node, title="Technologies", desc=desc)


register(Component(
    name="technology-grid", family="H", kind="svg",
    summary="Grouped skills shown as quiet chips, one group per row.",
    props={"groups": ListOf(Obj({
        "title": Str(max_len=40),
        "items": ListOf(Str(max_len=32), minimum=1, maximum=16),
    }), minimum=1, maximum=6)},
    animations=("none", "stagger-reveal"),
    render=_technologies,
    example={"groups": [{"title": "Languages", "items": ["Python", "SQL", "Bash"]},
                        {"title": "Tools", "items": ["Git", "pytest", "Docker"]}]},
))


# ---------- Family I: open source (each repository is a card that links to it) ----------


def _open_source(props, variant, options):
    drawings, parts = [], []
    for index, item in enumerate(props["items"]):
        body = Row(Stack([Text(item["name"], "heading"), Text(item["summary"], "small", tone="secondary")], gap=4.0),
                   Icon("code", 18.0), gap=16.0)
        drawings.append(Drawing(node=Card(body, variant="outline", padding=18), title=item["name"],
                                desc="%s: %s Opens the repository." % (item["name"], item["summary"])))
        parts.append('<a href="%s">{{drawing:%d}}</a>' % (html_text(item["url"]), index))
    return Rendered(markdown="\n\n".join(parts), drawings=drawings)


register(Component(
    name="open-source-list", family="I", kind="markdown",
    summary="Public projects as cards. Each card links to its repository, and shows a one-line summary.",
    props={"items": ListOf(Obj({
        "name": Str(max_len=80),
        "url": Https(),
        "summary": Str(max_len=200),
    }), minimum=1, maximum=12)},
    render=_open_source,
    example={"items": [{"name": "example-tool", "url": "https://example.com/",
                        "summary": "Command-line helper for tidy data files."}]},
))
