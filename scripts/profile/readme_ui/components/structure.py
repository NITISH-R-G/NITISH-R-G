"""Family J: layout and interaction. Section headers, paragraphs, expandable sections, separators, tables and footers."""

from __future__ import annotations

from ..layout import Hairline, Stack, Text
from ..markdown import html_text, link, table, text
from ..registry import Component, Rendered, register
from ..schema import BlockList, Https, ListOf, Obj, Span, Str

DATE_PATTERN = r"\d{4}-\d{2}-\d{2}"


def _paragraph(props, variant, options):
    if variant == "small":
        return Rendered(markdown="<sub>%s</sub>" % html_text(props["text"]))
    return Rendered(markdown=text(props["text"]))


register(Component(
    name="paragraph", family="J", kind="markdown",
    summary="A short paragraph of plain text. Markdown punctuation is escaped, so the words appear exactly as written.",
    props={"text": Str(max_len=600)},
    variants=("body", "small"),
    render=_paragraph,
    example={"text": "I build data tools, and I write the tests that keep them honest."},
))


def _section_header(props, variant, options):
    items = [Text(props["title"], "heading" if variant == "h3" else "title")]
    if props.get("subtitle"):
        items.append(Text(props["subtitle"], "small", tone="secondary"))
    if variant == "h2":
        items.append(Hairline(space=16.0))
    desc = "Section: %s." % props["title"]
    if props.get("subtitle"):
        desc += " %s." % props["subtitle"].rstrip(".")
    return Rendered(node=Stack(items, gap=6.0), title=props["title"], desc=desc)


register(Component(
    name="section-header", family="J", kind="svg",
    summary="A drawn section heading with a rule. Give the block an id and section-navigation can link to it.",
    props={"title": Str(max_len=80), "subtitle": Str(max_len=160, required=False)},
    variants=("h2", "h3"),
    animations=("none",),
    render=_section_header,
    example={"title": "Experience", "subtitle": "Roles, newest first"},
))


register(Component(
    name="expandable-section", family="J", kind="markdown",
    summary="A native disclosure. Its children are rendered inside it: Markdown, or drawings such as cards and charts. "
            "Disclosures may nest up to three levels.",
    props={
        "summary": Str(max_len=120),
        "children": BlockList(minimum=1, maximum=12, nested=True),
    },
    variants=("closed", "open"),
    render=None,
    container=True,
    example={"summary": "Earlier roles", "children": [
        {"component": "paragraph", "props": {"text": "Two earlier internships, both in data engineering."}},
    ]},
))


def _separator(props, variant, options):
    if variant == "space":
        return Rendered(markdown="&nbsp;")
    return Rendered(markdown="---")


register(Component(
    name="separator", family="J", kind="markdown",
    summary="A horizontal rule, or a blank line of space.",
    props={},
    variants=("rule", "space"),
    render=_separator,
    example={},
))


def _footer(props, variant, options):
    parts = [html_text(props["text"])]
    if props.get("date"):
        parts.append("&middot; Updated %s" % html_text(props["date"]))
    return Rendered(markdown='<p align="center"><sub>%s</sub></p>' % " ".join(parts))


register(Component(
    name="footer-note", family="J", kind="markdown",
    summary="A small centred footer line. The date is supplied by the profile; the library never reads the clock.",
    props={"text": Str(max_len=200), "date": Str(max_len=10, pattern=DATE_PATTERN, required=False)},
    render=_footer,
    example={"text": "Built with readme-ui", "date": "2026-01-15"},
))


def _table_check(props):
    width = len(props["headers"])
    return [("/rows/%d" % index, "has %d cells; the table has %d columns" % (len(row), width))
            for index, row in enumerate(props["rows"]) if len(row) != width]


def _table(props, variant, options):
    return Rendered(markdown=table(props["headers"], props["rows"]))


register(Component(
    name="table", family="J", kind="markdown",
    summary="A GitHub Markdown table. Use it only for data that is genuinely tabular; cards are better for profiles. "
            "Every row must have as many cells as there are headers.",
    props={
        "headers": ListOf(Str(max_len=40), minimum=1, maximum=6),
        "rows": ListOf(ListOf(Str(max_len=120), minimum=1, maximum=6), minimum=0, maximum=20),
    },
    render=_table,
    check=_table_check,
    example={"headers": ["Area", "Status"], "rows": [["Tests", "Passing"], ["Docs", "In progress"]]},
))


SEGMENT = Obj({
    "text": Span(max_len=400, required=False),
    "label": Str(max_len=120, required=False),
    "url": Https(required=False),
})


def _fragment(value):
    """Escapes one text fragment and keeps the spaces at its edges, so it joins the fragments around it."""
    core = value.strip()
    if not core:
        return " "
    lead = " " if value[:1].isspace() else ""
    trail = " " if value[-1:].isspace() else ""
    return lead + text(core) + trail


def _segment(segment):
    if "text" in segment:
        return _fragment(segment["text"])
    return link(segment["label"], segment["url"])


def _rich_check(props):
    problems = []
    for i, item in enumerate(props["items"]):
        for j, segment in enumerate(item):
            where = "/items/%d/%d" % (i, j)
            has_text = "text" in segment
            has_link = "label" in segment or "url" in segment
            if has_text and has_link:
                problems.append((where, "a segment is either text or a link, not both"))
            elif has_link and not ("label" in segment and "url" in segment):
                problems.append((where, "a link needs both a label and a url"))
            elif not has_text and not has_link:
                problems.append((where, "a segment needs text, or a label and a url"))
        if not any(("text" in s and s["text"].strip()) or "label" in s for s in item):
            problems.append(("/items/%d" % i, "an item needs visible text"))
    return problems


def _rich(props, variant, options):
    lines = []
    for item in props["items"]:
        content = "".join(_segment(segment) for segment in item).strip()
        if variant == "bullet":
            lines.append("- " + content)
        elif variant == "small":
            lines.append("<sub>%s</sub>" % content)
        else:
            lines.append(content)
    return Rendered(markdown=("\n" if variant == "bullet" else "\n\n").join(lines))


register(Component(
    name="rich-text", family="J", kind="markdown",
    summary="Paragraphs, bullets or small print built from text and links, so a link sits inside its sentence.",
    props={"items": ListOf(ListOf(SEGMENT, minimum=1, maximum=30), minimum=1, maximum=20)},
    variants=("paragraph", "bullet", "small"),
    render=_rich,
    check=_rich_check,
    example={"items": [[
        {"text": "Steps follow the "},
        {"label": "architecture document", "url": "https://example.com/architecture"},
        {"text": " and the code it describes."},
    ]]},
))
