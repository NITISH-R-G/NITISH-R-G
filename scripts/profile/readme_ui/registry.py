"""The component registry.

Each component is declared once: its props, variants, animations and renderer. Validation, rendering, the JSON Schema
export, the docs and the CLI all read that one declaration, so they cannot drift apart.
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from typing import Callable

from .errors import Issue
from .markdown import ANCHOR_PATTERN, MarkdownError, https
from .motion import ANIMATIONS
from .schema import REFERENCE_KEY, is_reference, validate_props
from .stages import declared_names

ALIGNMENTS = ("left", "center")
BLOCK_KEYS = frozenset({"component", "id", "props", "variant", "animation", "link", "align"})
_ANCHOR = re.compile(ANCHOR_PATTERN)


@dataclass(frozen=True)
class Options:
    """Render options the builder chooses for one output: the colour mode and the motion preset."""

    mode: str = "light"
    animation: str = "none"


@dataclass
class Drawing:
    """A drawing that a Markdown component places inline, such as a clickable button or a card inside a link.

    The component writes ``{{drawing:N}}`` where the Nth drawing goes. The builder renders it in both colour modes and
    replaces the marker with a theme-aware picture. ``fit`` sizes the drawing to its own width instead of the column.
    """

    node: object
    title: str
    desc: str = ""
    fit: bool = False
    width: int | None = None


@dataclass
class Rendered:
    """What a component produces. Markdown components set ``markdown`` (and optionally ``drawings``); SVG components set
    ``node``."""

    markdown: str = ""
    node: object = None
    title: str = ""
    desc: str = ""
    css: str = ""
    flow_steps: int = 0
    drawings: list = field(default_factory=list)


@dataclass(frozen=True)
class Component:
    name: str
    family: str
    kind: str  # "svg" (an outlined drawing, rendered once per colour mode) or "markdown" (GitHub Markdown and HTML)
    summary: str
    props: dict
    render: Callable | None = None  # None only for containers, whose children the builder renders
    variants: tuple = ("default",)
    animations: tuple = ("none",)
    example: dict = field(default_factory=dict)
    check: Callable | None = None  # cross-field check: props -> [(relative pointer, message)]
    container: bool = False  # holds other blocks; the builder renders them and nests their output
    dynamic: tuple = ()  # props that a provider fills; each may hold a data reference instead of a literal value


REGISTRY: dict = {}


def register(component: Component) -> Component:
    if component.kind not in ("svg", "markdown"):
        raise ValueError("%s: kind must be 'svg' or 'markdown'" % component.name)
    if component.name in REGISTRY:
        raise ValueError("component %r is registered twice" % component.name)
    if component.render is None and not component.container:
        raise ValueError("%s needs a render function unless it is a container" % component.name)
    unknown = [a for a in component.animations if a not in ANIMATIONS]
    if unknown:
        raise ValueError("%s: unknown animations %s" % (component.name, unknown))
    if "none" not in component.animations:
        raise ValueError("%s must accept animation 'none'" % component.name)
    missing = [name for name in component.dynamic if name not in component.props]
    if missing:
        raise ValueError("%s: dynamic props %s are not props of this component" % (component.name, missing))
    REGISTRY[component.name] = component
    return component


def _data_references(props, pointer: str, comp: Component, declared, issues: list):
    """Finds the props that hold a data reference. Returns their names, or None when a reference is not allowed here.

    ``declared`` is the set of source names while an authored profile is checked, and None for renderer input.
    """
    if not isinstance(props, dict):
        return []
    found = [key for key, value in props.items() if is_reference(value)]
    blocked = False
    for key in found:
        where = "%s/props/%s" % (pointer, key)
        name = props[key][REFERENCE_KEY]
        if declared is None:
            issues.append(Issue(where, "is a data reference; resolve the profile before rendering it"))
            blocked = True
        elif key not in comp.dynamic:
            issues.append(Issue(where, "takes a literal value; only %s can take a data reference"
                                % (", ".join(comp.dynamic) or "none")))
            blocked = True
        elif name not in declared:
            issues.append(Issue(where, "no data source named %r; declare it in data" % name))
    return None if blocked else found


def validate_block(block, pointer: str, issues: list, *, nested: bool = False):
    """Checks one block. Returns the cleaned block, with defaults applied, or None when it cannot be used."""
    if not isinstance(block, dict):
        issues.append(Issue(pointer, "a block must be an object"))
        return None
    before = len(issues)
    for key in block:
        if key not in BLOCK_KEYS:
            issues.append(Issue("%s/%s" % (pointer, key), "unknown block property"))
    name = block.get("component")
    if not isinstance(name, str) or name not in REGISTRY:
        hint = difflib.get_close_matches(str(name), list(REGISTRY), n=1)
        suffix = "; did you mean %r?" % hint[0] if hint else ""
        issues.append(Issue(pointer + "/component", "unknown component %r%s" % (name, suffix)))
        return None
    comp = REGISTRY[name]
    if comp.container and pointer.count("/props/children/") >= 3:
        issues.append(Issue(pointer, "expandable sections support up to three levels"))
        return None
    variant = block.get("variant", comp.variants[0])
    if variant not in comp.variants:
        issues.append(Issue(pointer + "/variant", "%s has variants: %s" % (name, ", ".join(comp.variants))))
    animation = block.get("animation", "none")
    if animation not in comp.animations:
        issues.append(Issue(pointer + "/animation", "%s supports: %s" % (name, ", ".join(comp.animations))))
    block_id = block.get("id")
    if block_id is not None:
        if nested:
            issues.append(Issue(pointer + "/id", "nested blocks cannot have ids"))
        elif not (isinstance(block_id, str) and _ANCHOR.fullmatch(block_id)):
            issues.append(Issue(pointer + "/id", "ids are lower-case words with hyphens, starting with a letter"))
    align = block.get("align", "left")
    if align not in ALIGNMENTS:
        issues.append(Issue(pointer + "/align", "must be one of %s" % ", ".join(ALIGNMENTS)))
    link = block.get("link")
    if link is not None:
        if comp.kind != "svg":
            issues.append(Issue(pointer + "/link", "link applies to SVG components only"))
        elif not isinstance(link, str) or link.startswith("#"):
            issues.append(Issue(pointer + "/link", "a link must be an https URL"))
        else:
            try:
                https(link)
            except MarkdownError as exc:
                issues.append(Issue(pointer + "/link", str(exc)))
    props_raw = block.get("props", {})
    references = _data_references(props_raw, pointer, comp, declared_names(), issues)
    if references is None:
        return None
    props = validate_props(comp.props, props_raw, pointer + "/props", issues, deferred=frozenset(references))
    # Cross-field checks need the values, so they run once the references are resolved.
    if props is not None and comp.check is not None and not references:
        for relative, message in comp.check(props):
            issues.append(Issue(pointer + "/props" + relative, message))
    if props is None or len(issues) > before:
        return None
    return {"component": name, "id": block_id, "variant": variant, "animation": animation,
            "align": align, "link": link, "props": props}


def validate_block_list(blocks, pointer: str, issues: list, *, nested: bool = False):
    if not isinstance(blocks, list):
        issues.append(Issue(pointer, "must be a list of blocks"))
        return None
    clean = []
    ok = True
    for index, block in enumerate(blocks):
        result = validate_block(block, "%s/%d" % (pointer, index), issues, nested=nested)
        if result is None:
            ok = False
        else:
            clean.append(result)
    return clean if ok else None


def render_block(block: dict, options: Options) -> Rendered:
    comp = REGISTRY[block["component"]]
    if comp.render is None:
        raise ValueError("%s is a container; the builder renders its children" % comp.name)
    return comp.render(block["props"], block["variant"], options)
