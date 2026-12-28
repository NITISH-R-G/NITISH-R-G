"""Family C (experience), family D (projects) and family E (achievements).

Cards are built from the same parts: a header with a logo slot, a title, a one-line summary, verified facts, and chips.
Long material belongs in a native disclosure, so the main view stays scannable.
"""

from __future__ import annotations

from ..layout import (Avatar, Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle, Chips, Grid, Hairline,
                      Icon, Lead, Logo, Metric, Node, Row, Stack, Status, Text, initials)
from ..motion import reveal_style
from ..registry import Component, Rendered, register
from ..schema import Int, ListOf, Obj, Str
from ..svg import circle, num, rect, stroke_path

LOGO_PATH = Str(max_len=4000, pattern=r"[MmLlHhVvCcSsQqTtZzAa0-9eE .,+\-]*", required=False)
_CURRENT = "present"


def _is_current(period: str) -> bool:
    return _CURRENT in period.lower()


def _mark(name: str, logo: str | None, size: float) -> Node:
    """The organisation's logo when a path is given, otherwise its initials in a ring."""
    if logo:
        return Logo(logo, size=size)
    return Avatar(initials(name), size=size)


class Timeline(Node):
    """Employment roles, newest first. A filled node marks a role that is still running; a ring marks a finished one.
    The rail joins the first node to the last, so it never runs past the final entry."""

    RAIL_X = 7.0
    TEXT_X = 34.0
    GAP = 22.0
    NODE_Y = 8.45  # centre of the first line: the 13 px period label at a 1.3 line height

    def __init__(self, items, *, stagger=False, draw=False):
        self.items = items
        self.rows = []
        for item in items:
            meta = [Text(item["period"], "label", tone="muted"), Text(item["role"], "heading"),
                    Text(item["organisation"], "small", tone="secondary")]
            if item.get("summary"):
                meta.append(Text(item["summary"], "small", tone="secondary"))
            side = _mark(item["organisation"], item.get("logo"), 34.0)
            self.rows.append(Row(Stack(meta, gap=3.0), side, gap=14.0))
        self.stagger = stagger
        self.draw = draw

    def _layout(self, ctx, width):
        spans = []
        cursor = 0.0
        for row in self.rows:
            height = row.measure(ctx, width - self.TEXT_X)
            spans.append((cursor, height))
            cursor += height + self.GAP
        return spans, cursor - self.GAP

    def measure(self, ctx, width):
        return self._layout(ctx, width)[1]

    def paint(self, ctx, x, y, width):
        spans, _ = self._layout(ctx, width)
        out = []
        if len(spans) > 1:
            top = y + spans[0][0] + self.NODE_Y
            bottom = y + spans[-1][0] + self.NODE_Y
            out.append(stroke_path("M%s %s V%s" % (num(x + self.RAIL_X), num(top), num(bottom)), ctx.ink,
                                   ctx.opacity("line"), 1.5, cls="draw" if self.draw else None,
                                   path_length=self.draw))
        for index, (row, (offset, _), item) in enumerate(zip(self.rows, spans, self.items)):
            cy = y + offset + self.NODE_Y
            if _is_current(item["period"]):
                node = circle(x + self.RAIL_X, cy, 5.0, fill=ctx.ink)
            else:
                node = circle(x + self.RAIL_X, cy, 4.5, fill=ctx.page, stroke=ctx.ink,
                              stroke_opacity=ctx.opacity("muted"), stroke_width=1.5)
            piece = node + row.paint(ctx, x + self.TEXT_X, y + offset, width - self.TEXT_X)
            if self.stagger:
                piece = '<g class="row" %s>%s</g>' % (reveal_style(index), piece)
            out.append(piece)
        return "".join(out)


def _timeline(props, variant, options):
    node = Card(Timeline(props["items"], stagger=options.animation == "stagger-reveal",
                         draw=options.animation == "draw-axis"), variant="plain", padding=8)
    desc = "Roles, newest first. " + " ".join(
        "%s at %s, %s%s." % (i["role"], i["organisation"], i["period"],
                             " (running)" if _is_current(i["period"]) else "") for i in props["items"])
    return Rendered(node=node, title="Experience timeline", desc=desc)


register(Component(
    name="experience-timeline", family="C", kind="svg",
    summary="Employment roles on a timeline. A filled node marks a role still running; the logo slot takes a path or "
            "shows initials.",
    props={"items": ListOf(Obj({
        "period": Str(max_len=60),
        "role": Str(max_len=120),
        "organisation": Str(max_len=120),
        "summary": Str(max_len=300, required=False),
        "logo": LOGO_PATH,
    }), minimum=1, maximum=12)},
    animations=("none", "stagger-reveal", "draw-axis"),
    render=_timeline,
    example={"items": [
        {"period": "2023 to present", "role": "Data Engineer", "organisation": "Example Labs"},
        {"period": "2021 to 2023", "role": "Analyst", "organisation": "Sample Works",
         "summary": "Built the first reporting pipeline."},
        {"period": "2020", "role": "Intern", "organisation": "Demo Group"},
    ]},
))


def _experience(props, variant, options):
    current = _is_current(props["period"])
    top = Status("Current role", "active") if current else Text(props["period"], "label", tone="muted")
    meta = props["organisation"] + (", " + props["location"] if props.get("location") else "")
    items = [top, CardTitle(props["role"]), CardDescription(meta), Text(props["summary"], "body")]
    if props.get("highlights"):
        items.append(Stack([Lead(Icon("check", 14.0), Text(h, "small", tone="secondary"), gap=9.0)
                            for h in props["highlights"]], gap=8.0))
    if props.get("skills"):
        items.append(CardFooter(Chips(props["skills"], "outline")))
    body = Row(Stack(items, gap=12.0), _mark(props["organisation"], props.get("logo"), 40.0), gap=16.0)
    node = Card(CardContent(body, gap=0.0, reveal=True), variant=variant)
    desc = "%s at %s, %s. %s" % (props["role"], props["organisation"], props["period"], props["summary"])
    if current:
        desc = "Current role: " + desc
    if props.get("highlights"):
        desc += " Verified outcomes: " + "; ".join(props["highlights"]) + "."
    return Rendered(node=node, title=props["role"], desc=desc)


register(Component(
    name="experience-card", family="C", kind="svg",
    summary="One role as a card: logo slot, role, organisation, dates, a summary, verified outcomes and skills. A period "
            "that says 'present' marks the card as the current role.",
    props={
        "role": Str(max_len=120),
        "organisation": Str(max_len=120),
        "period": Str(max_len=60),
        "location": Str(max_len=60, required=False),
        "summary": Str(max_len=400),
        "logo": LOGO_PATH,
        "highlights": ListOf(Str(max_len=240), minimum=0, maximum=6, required=False),
        "skills": ListOf(Str(max_len=32), minimum=0, maximum=12, required=False),
    },
    variants=("outline", "filled", "plain"),
    animations=("none", "stagger-reveal"),
    render=_experience,
    example={
        "role": "Data Engineer",
        "organisation": "Example Labs",
        "period": "2023 to present",
        "location": "Remote",
        "summary": "Owns the ingestion pipelines for the analytics platform.",
        "highlights": ["Cut the nightly load time by 40 percent", "Wrote the on-call runbook"],
        "skills": ["Python", "SQL", "Airflow"],
    },
))


def _flow_check(props):
    loop = props.get("loop")
    if not loop:
        return []
    issues = []
    steps = len(props["steps"])
    for key in ("from", "to"):
        if loop[key] > steps:
            issues.append(("/loop/%s" % key, "refers to step %d, but there are only %d steps" % (loop[key], steps)))
    if loop["from"] == loop["to"]:
        issues.append(("/loop", "from and to must be different steps"))
    return issues


class Flow(Node):
    """Boxes stacked top to bottom, joined by arrows. An optional loop returns from one box to an earlier one.

    Under pulse-flow motion each box lights in turn and a packet travels down each arrow."""

    BOX_PAD = 16.0
    GAP = 24.0
    LOOP = 24.0
    RADIUS = 10.0

    def __init__(self, title, steps, *, loop=None, pulse=False):
        self.title = Text(title, "heading")
        self.boxes = []
        for step in steps:
            parts = [Text(step["label"], "heading")]
            if step.get("detail"):
                parts.append(Text(step["detail"], "small", tone="secondary"))
            self.boxes.append(Stack(parts, gap=4.0))
        self.loop = loop
        self.pulse = pulse

    def _layout(self, ctx, width):
        inner = width - self.LOOP - 2 * self.BOX_PAD
        cursor = self.title.measure(ctx, width) + 18.0
        spans = []
        for box in self.boxes:
            height = box.measure(ctx, inner) + 2 * self.BOX_PAD
            spans.append((cursor, height))
            cursor += height + self.GAP
        return spans, cursor - self.GAP

    def measure(self, ctx, width):
        return self._layout(ctx, width)[1]

    def paint(self, ctx, x, y, width):
        spans, _ = self._layout(ctx, width)
        box_width = width - self.LOOP
        inner = box_width - 2 * self.BOX_PAD
        centre = x + box_width / 2.0
        out = [self.title.paint(ctx, x, y, width)]
        for index, (offset, height) in enumerate(spans):
            top = y + offset
            out.append(rect(x + 0.75, top + 0.75, box_width - 1.5, height - 1.5, rx=self.RADIUS, stroke=ctx.ink,
                            stroke_opacity=ctx.opacity("line"), stroke_width=1.5))
            if self.pulse:
                # The lit overlay is invisible at rest, so the static drawing is the plain box.
                out.append(rect(x + 0.75, top + 0.75, box_width - 1.5, height - 1.5, rx=self.RADIUS, stroke=ctx.ink,
                                stroke_width=1.5, cls="lit", style="--i:%d" % index, opacity=0))
            out.append(self.boxes[index].paint(ctx, x + self.BOX_PAD, top + self.BOX_PAD, inner))
            if index + 1 < len(spans):
                start = top + height
                arrow_end = y + spans[index + 1][0] - 8.0
                out.append(stroke_path("M%s %s V%s" % (num(centre), num(start), num(arrow_end)), ctx.ink,
                                       ctx.opacity("muted"), 1.5))
                out.append(stroke_path("M%s %s L%s %s L%s %s" % (
                    num(centre - 5), num(arrow_end), num(centre), num(arrow_end + 8), num(centre + 5),
                    num(arrow_end)), ctx.ink, ctx.opacity("muted"), 1.5))
                if self.pulse:
                    out.append(circle(centre, start + 3.0, 3.5, fill=ctx.ink, cls="packet",
                                      style="--i:%d" % index, opacity=0))
        if self.loop is not None:
            source, target = self.loop
            source_y = y + spans[source][0] + spans[source][1] / 2.0
            target_y = y + spans[target][0] + spans[target][1] / 2.0
            edge = x + box_width
            far = x + width - 4.0
            out.append(stroke_path("M%s %s H%s V%s H%s" % (num(edge), num(source_y), num(far), num(target_y),
                                                           num(edge + 4)), ctx.ink, ctx.opacity("muted"), 1.5))
            out.append(stroke_path("M%s %s L%s %s L%s %s" % (num(edge + 10), num(target_y - 5), num(edge + 4),
                                                             num(target_y), num(edge + 10), num(target_y + 5)),
                                   ctx.ink, ctx.opacity("muted"), 1.5))
        return "".join(out)


def _flow(props, variant, options):
    steps = props["steps"]
    loop = None
    if props.get("loop"):
        loop = (props["loop"]["from"] - 1, props["loop"]["to"] - 1)
    node = Card(Flow(props["title"], steps, loop=loop, pulse=options.animation == "pulse-flow"),
                variant="plain", padding=8)
    labels = [step["label"] for step in steps]
    desc = "%s. Flow: %s." % (props["title"], " then ".join(labels))
    if loop is not None:
        desc += " The flow returns from %s to %s." % (labels[loop[0]], labels[loop[1]])
    return Rendered(node=node, title=props["title"], desc=desc, flow_steps=len(steps))


register(Component(
    name="architecture-flow", family="D", kind="svg",
    summary="A vertical flow of steps with arrows and an optional return loop. Pulse-flow lights each step in turn. "
            "Put it inside an expandable section: it is detail, not a headline.",
    props={
        "title": Str(max_len=80),
        "steps": ListOf(Obj({
            "label": Str(max_len=60),
            "detail": Str(max_len=160, required=False),
        }), minimum=2, maximum=8),
        "loop": Obj({"from": Int(minimum=1, maximum=8), "to": Int(minimum=1, maximum=8)}, required=False),
    },
    animations=("none", "pulse-flow"),
    render=_flow,
    check=_flow_check,
    example={"title": "Data flow",
             "steps": [{"label": "Ingest", "detail": "Pull raw files nightly"},
                       {"label": "Validate", "detail": "Reject malformed rows"},
                       {"label": "Transform", "detail": "Apply the shared schema"},
                       {"label": "Publish", "detail": "Write the reporting tables"}],
             "loop": {"from": 4, "to": 2}},
))


def _metric_cells(metrics):
    return [Metric(item["value"], item["label"]) for item in metrics]


def _project(props, variant, options):
    lead = []
    if props.get("status"):
        lead.append(Status(props["status"]))
    lead.append(CardHeader(CardTitle(props["name"]), CardDescription(props["summary"])))
    # The mark sits beside the header only, so the metrics and facts keep the full width of the card.
    items = [Row(Stack(lead, gap=10.0), _mark(props["name"], props.get("logo"), 40.0), gap=16.0)]
    if props.get("metrics"):
        items.append(Grid(_metric_cells(props["metrics"]), columns="auto", max_columns=3, gap_x=18.0, gap_y=14.0))
    if props.get("facts"):
        items.append(Stack([Lead(Icon("check", 14.0), Text(f, "small", tone="secondary"), gap=9.0)
                            for f in props["facts"]], gap=8.0))
    if props.get("stack"):
        items.append(CardFooter(Chips(props["stack"], "quiet")))
    node = Card(CardContent(*items, gap=16.0, reveal=True), variant=variant)
    desc = "%s. %s" % (props["name"], props["summary"])
    if props.get("status"):
        desc += " Status: %s." % props["status"]
    if props.get("metrics"):
        desc += " Metrics: " + "; ".join("%s %s" % (m["value"], m["label"]) for m in props["metrics"]) + "."
    if props.get("stack"):
        desc += " Built with " + ", ".join(props["stack"]) + "."
    return Rendered(node=node, title=props["name"], desc=desc)


register(Component(
    name="project-card", family="D", kind="svg",
    summary="A project card: name, a one-line statement, verified metrics, facts, technologies and a status. Architecture "
            "and sources belong in an expandable section beside it.",
    props={
        "name": Str(max_len=80),
        "summary": Str(max_len=240),
        "status": Str(max_len=40, required=False),
        "logo": LOGO_PATH,
        "metrics": ListOf(Obj({"value": Str(max_len=12), "label": Str(max_len=40)}), minimum=0, maximum=3,
                          required=False),
        "facts": ListOf(Str(max_len=200), minimum=0, maximum=4, required=False),
        "stack": ListOf(Str(max_len=32), minimum=0, maximum=8, required=False),
    },
    variants=("outline", "filled", "plain"),
    animations=("none", "stagger-reveal"),
    render=_project,
    example={"name": "example-tool", "summary": "Command-line helper for tidy data files.",
             "status": "Open source", "metrics": [{"value": "3", "label": "Platforms tested"}],
             "facts": ["Released as a Python package"], "stack": ["Python", "pytest"]},
))


def _achievement_rows(items):
    rows = []
    for item in items:
        tail = " · ".join(part for part in (item.get("issuer"), item.get("year")) if part)
        parts = [Text(item["title"], "heading")]
        if tail:
            parts.append(Text(tail, "label", tone="muted"))
        if item.get("detail"):
            parts.append(Text(item["detail"], "small", tone="secondary"))
        rows.append(Lead(Icon("award", 18.0), Stack(parts, gap=3.0), gap=12.0))
    return rows


def _achievements(props, variant, options):
    rows = _achievement_rows(props["items"])
    items = []
    for index, row in enumerate(rows):
        if index:
            items.append(Hairline(space=14.0))
        items.append(row)
    node = Card(CardContent(*items, gap=0.0, reveal=True), variant="plain", padding=8)
    desc = "Recognition: " + " ".join(
        "%s%s." % (i["title"], (", " + i["issuer"]) if i.get("issuer") else "") for i in props["items"])
    return Rendered(node=node, title="Recognition", desc=desc)


register(Component(
    name="achievement-list", family="E", kind="svg",
    summary="Awards and recognition, one row each, with the issuer and year where known. Ranks appear only when given.",
    props={"items": ListOf(Obj({
        "title": Str(max_len=160),
        "issuer": Str(max_len=120, required=False),
        "year": Str(max_len=4, pattern=r"\d{4}", required=False),
        "detail": Str(max_len=200, required=False),
    }), minimum=1, maximum=20)},
    animations=("none", "stagger-reveal"),
    render=_achievements,
    example={"items": [{"title": "Example Hackathon, first place", "issuer": "Example Community", "year": "2024"},
                       {"title": "Dean's list", "issuer": "Example University", "year": "2021",
                        "detail": "Awarded for two consecutive years"}]},
))
