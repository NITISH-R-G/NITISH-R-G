"""The stages a profile passes through before it is rendered, and the helpers that move it from one stage to the next.

1. Authored configuration. The profile file as its author writes it. A dynamic property, one that a provider fills (such
   as the weekly activity of a skyline), may hold a data reference, {"$data": "weeks"}, in place of a literal value. Text
   may hold a placeholder, {{data.UPDATED}}. Every reference and placeholder must name a source that the profile declares
   in its "data" section. Nothing is read from disk at this stage, so a valid authored profile does not need its data to
   exist yet.
2. Dynamic provider configuration. The "data" section. Each named source gives the JSON file that holds its value, the
   dotted path that selects the value, a format for text, and an optional limit and field list for a list.
3. Resolved runtime data. Every declared source is read and selected from its file. A missing file, a missing path or a
   value of the wrong shape is an error, reported at the pointer of the source that failed.
4. Final renderer input. References and placeholders are replaced by their values, and the result is validated with the
   renderer's rules. The renderer accepts only this stage, so placeholder text is never drawn.

``profile.resolve`` runs stages 1 to 4 in order. ``profile.validate_profile`` checks one stage at a time.
"""

from __future__ import annotations

import copy
import json
import re
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import Issue
from .schema import NAME_PATTERN, REFERENCE_KEY, Enum, Int, ListOf, NamedMap, Obj, Str, is_reference

AUTHORED = "authored"
RENDER = "render"
STAGES = (AUTHORED, RENDER)

PLACEHOLDER = re.compile(r"\{\{data\.(%s)\}\}" % NAME_PATTERN)
DATA_FORMATS = ("value", "text", "date", "thousands")
DATA_FILE_PATTERN = r"[A-Za-z0-9._/-]{1,160}"
DATA_PATH_PATTERN = r"[A-Za-z0-9_]{1,40}(\.[A-Za-z0-9_]{1,40}){0,8}"
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")

SOURCE = Obj({
    "file": Str(max_len=160, pattern=DATA_FILE_PATTERN, description="JSON file, relative to the data folder."),
    "path": Str(max_len=368, pattern=DATA_PATH_PATTERN,
                description="Dotted path to the value. A list item is selected by its index, for example top.0."),
    "format": Enum(DATA_FORMATS, required=False, default="value",
                   description="value keeps the selected value as it is; text, date and thousands format it for a "
                               "placeholder."),
    "limit": Int(minimum=1, maximum=500, required=False, description="Keep only the first N items of a list."),
    "fields": ListOf(item=Str(max_len=40, pattern=NAME_PATTERN), minimum=1, maximum=12, required=False,
                     description="Keep only these fields of each item in a list."),
})
DATA_SECTION = NamedMap(value=SOURCE, maximum=40, required=False,
                        description="Named data sources. A reference or placeholder names one of them.")


_declared: ContextVar = ContextVar("readme_ui_declared_data", default=None)


@contextmanager
def _scope(names):
    token = _declared.set(names)
    try:
        yield
    finally:
        _declared.reset(token)


def authored_scope(names):
    """Inside this scope, validation accepts data references and checks them against ``names``."""
    return _scope(frozenset(names))


def render_scope():
    """Inside this scope, validation accepts renderer input only: a data reference is an error."""
    return _scope(None)


def declared_names():
    """The source names declared by the authored profile being checked, or None when checking renderer input."""
    return _declared.get()


@dataclass(frozen=True)
class Source:
    """One resolved data source: the selected value, and the text that a placeholder shows for it (or None)."""

    name: str
    file: str
    path: str
    value: Any
    text: str | None


def _scalar(node) -> bool:
    return isinstance(node, (str, int, float)) and not isinstance(node, bool)


def _format(node, fmt: str, where: str, issues: list):
    """Stage 3: the text a placeholder shows for a selected value. None when the value is not a single value."""
    if fmt == "date":
        if isinstance(node, str) and _DATE.match(node):
            return node[:10]
        issues.append(Issue(where, "must select a string that starts with a YYYY-MM-DD date"))
        return None
    if fmt == "thousands":
        if isinstance(node, int) and not isinstance(node, bool):
            return f"{node:,}"
        issues.append(Issue(where, "must select a whole number"))
        return None
    if fmt == "text":
        if _scalar(node):
            return str(node)
        issues.append(Issue(where, "must select a single value (text or a number)"))
        return None
    return str(node) if _scalar(node) else None


def load_source(name: str, spec: dict, root, issues: list) -> Source | None:
    """Stage 3: reads one declared source from ``root``. Problems are appended to ``issues`` at the source's pointer.

    Messages name the file relative to the data folder, never an absolute path.
    """
    where = "/data/%s" % name
    base = Path(root).resolve()
    target = (base / spec["file"]).resolve()
    if base not in target.parents:
        issues.append(Issue(where + "/file", "must stay inside the data folder"))
        return None
    if not target.is_file():
        issues.append(Issue(where + "/file", "%s does not exist; write it, then resolve the profile again" % spec["file"]))
        return None
    try:
        document = json.loads(target.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        issues.append(Issue(where + "/file", "%s is not valid JSON (line %d, column %d)"
                            % (spec["file"], exc.lineno, exc.colno)))
        return None
    except (OSError, UnicodeDecodeError):
        issues.append(Issue(where + "/file", "%s could not be read as UTF-8 text" % spec["file"]))
        return None
    node = document
    for part in spec["path"].split("."):
        if isinstance(node, dict) and part in node:
            node = node[part]
        elif isinstance(node, list) and part.isdigit() and int(part) < len(node):
            node = node[int(part)]
        else:
            issues.append(Issue(where + "/path", "%s has no value at %r" % (spec["file"], spec["path"])))
            return None
    fields, limit = spec.get("fields"), spec.get("limit")
    if isinstance(node, list):
        if fields is not None:
            narrowed = []
            for index, item in enumerate(node):
                if not isinstance(item, dict) or any(field not in item for field in fields):
                    issues.append(Issue(where + "/fields", "item %d at %r lacks one of the listed fields"
                                        % (index, spec["path"])))
                    return None
                narrowed.append({field: item[field] for field in fields})
            node = narrowed
        if limit is not None:
            node = node[:limit]
    elif fields is not None or limit is not None:
        issues.append(Issue(where, "limit and fields apply only when the path selects a list"))
        return None
    before = len(issues)
    text = _format(node, spec.get("format", "value"), where + "/format", issues)
    if len(issues) > before:
        return None
    return Source(name, spec["file"], spec["path"], node, text)


def substitute(node, sources: dict, issues: list, pointer: str = ""):
    """Stage 4: a copy of ``node`` with every data reference and placeholder replaced by its resolved value."""
    if is_reference(node):
        name = node[REFERENCE_KEY]
        if name not in sources:
            issues.append(Issue(pointer, "no resolved data source named %r" % name))
            return node
        return copy.deepcopy(sources[name].value)
    if isinstance(node, str):
        def fill(match):
            name = match.group(1)
            source = sources.get(name)
            if source is None or source.text is None:
                issues.append(Issue(pointer, "{{data.%s}} needs a data source that selects a single value" % name))
                return match.group(0)
            return source.text
        return PLACEHOLDER.sub(fill, node)
    if isinstance(node, dict):
        return {key: substitute(value, sources, issues, "%s/%s" % (pointer, key)) for key, value in node.items()}
    if isinstance(node, list):
        return [substitute(value, sources, issues, "%s/%d" % (pointer, index)) for index, value in enumerate(node)]
    return node


def strings(node, pointer: str = ""):
    """Every string in a profile, with its JSON pointer, depth first."""
    if isinstance(node, str):
        yield pointer, node
    elif isinstance(node, dict):
        for key, value in node.items():
            yield from strings(value, "%s/%s" % (pointer, key))
    elif isinstance(node, list):
        for index, value in enumerate(node):
            yield from strings(value, "%s/%d" % (pointer, index))
