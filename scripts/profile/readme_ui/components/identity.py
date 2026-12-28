"""Family A (identity) and family B (navigation and actions).

Every button here is a drawing inside a real link. Section navigation links to in-page anchors; link rows link to https
destinations. Neither can be rendered without a destination, because the destination is a required prop.
"""

from __future__ import annotations

from ..layout import Avatar, Card, Chips, Pill, Row, Stack, Status, Text, initials
from ..markdown import ANCHOR_PATTERN, html_text, picture
from ..registry import Component, Drawing, Rendered, register
from ..schema import Https, Int, ListOf, Obj, Source, Str

ANCHOR = Str(max_len=64, pattern=ANCHOR_PATTERN)
BUTTON_GAP = "&nbsp;&nbsp;"


# ---------- Family A: identity ----------


def _hero(props, variant, options):
    top_items = [Status(props["status"])] if props.get("status") else []
    # The name shares its row with the monogram, so it may shrink (to 30 px) rather than fail on a long name.
    top_items.append(Text(props["name"], "display", fit_min=30))
    head = Row(Stack(top_items, gap=10.0), Avatar(initials(props["name"]), size=56.0))
    items = [head, Text(props["headline"], "lead"), Text(props["summary"], "body")]
    if props.get("chips"):
        items.append(Chips(props["chips"], "quiet"))
    sentences = [props["name"], props["headline"], props["summary"]]
    if props.get("status"):
        sentences.append(props["status"])
    if props.get("chips"):
        sentences.append("Tags: " + ", ".join(props["chips"]))
    desc = ". ".join(s.rstrip(".") for s in sentences) + "."
    frame = "outline" if variant == "framed" else "plain"
    node = Card(Stack(items, gap=16.0, reveal=True), variant=frame, padding=24)
    return Rendered(node=node, title=props["name"], desc=desc)


register(Component(
    name="profile-hero", family="A", kind="svg",
    summary="Identity masthead: monogram, name, headline, summary, an optional status and tags.",
    props={
        "name": Str(max_len=60),
        "headline": Str(max_len=140),
        "summary": Str(max_len=320),
        "status": Str(max_len=80, required=False),
        "chips": ListOf(Str(max_len=40), minimum=0, maximum=8, required=False),
    },
    variants=("framed", "plain"),
    animations=("none", "stagger-reveal"),
    render=_hero,
    example={
        "name": "Ada Example",
        "headline": "Software engineer building reliable data tools",
        "summary": "I write data pipelines, small web tools and the tests that keep them honest.",
        "status": "Open to collaboration",
        "chips": ["Python", "SQL", "Testing"],
    },
))


# ---------- Family B: navigation and actions ----------


def _navigation(props, variant, options):
    drawings, links = [], []
    for index, item in enumerate(props["items"]):
        pill = Pill(item["label"], variant="secondary")
        drawings.append(Drawing(node=pill, title=item["label"], desc="Go to %s" % item["label"], fit=True))
        links.append('<a href="#%s">{{drawing:%d}}</a>' % (item["anchor"], index))
    return Rendered(markdown='<p align="center">\n%s\n</p>' % BUTTON_GAP.join(links), drawings=drawings)


register(Component(
    name="section-navigation", family="B", kind="markdown",
    summary="A centred row of pill buttons that jump to block ids. The build checks that every target exists.",
    props={"items": ListOf(Obj({"label": Str(max_len=40), "anchor": ANCHOR}), minimum=1, maximum=12)},
    render=_navigation,
    example={"items": [{"label": "About", "anchor": "about"}, {"label": "Experience", "anchor": "experience"},
                       {"label": "Projects", "anchor": "projects"}, {"label": "Contact", "anchor": "contact"}]},
))


def _links(props, variant, options):
    drawings, links = [], []
    for index, item in enumerate(props["items"]):
        if variant == "primary":
            pill = Pill(item["label"], variant="primary", icon="link")
        elif variant == "secondary":
            pill = Pill(item["label"], variant="secondary", icon="link")
        else:
            pill = Pill(item["label"], variant="outline", icon="link")
        drawings.append(Drawing(node=pill, title=item["label"], desc="%s (external link)" % item["label"], fit=True))
        links.append('<a href="%s">{{drawing:%d}}</a>' % (html_text(item["url"]), index))
    return Rendered(markdown='<p align="center">\n%s\n</p>' % BUTTON_GAP.join(links), drawings=drawings)


register(Component(
    name="link-row", family="B", kind="markdown",
    summary="A centred row of link buttons to https destinations. Each button is an image inside its link.",
    props={"items": ListOf(Obj({"label": Str(max_len=40), "url": Https()}), minimum=1, maximum=12)},
    variants=("outline", "secondary", "primary"),
    render=_links,
    example={"items": [{"label": "GitHub", "url": "https://github.com/example"},
                       {"label": "Website", "url": "https://example.com/"}]},
))


def _images(props, variant, options):
    pictures = [picture(item["light"], item.get("dark"), alt=item["alt"], width=item.get("width"),
                        href=item.get("href"), still=item.get("still")) for item in props["items"]]
    if variant == "stack":
        return Rendered(markdown="\n\n".join('<p align="center">%s</p>' % p for p in pictures))
    return Rendered(markdown='<p align="center">\n%s\n</p>' % "\n".join(pictures))


register(Component(
    name="image-row", family="B", kind="markdown",
    summary="Images with optional dark variants, in a row or a stack. Sources are https URLs or repository paths.",
    props={"items": ListOf(Obj({
        "alt": Str(max_len=240),
        "light": Source(),
        "dark": Source(required=False),
        "still": Source(required=False),
        "href": Https(required=False),
        "width": Int(minimum=16, maximum=1200, required=False),
    }), minimum=1, maximum=12)},
    variants=("row", "stack"),
    render=_images,
    example={"items": [{"alt": "Example badge", "light": "https://example.com/badge.svg",
                        "dark": "https://example.com/badge-dark.svg", "href": "https://example.com/"}]},
))
