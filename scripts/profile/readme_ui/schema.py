"""Property specs. One declaration per property drives validation, defaults, the JSON Schema export and the docs.

Each ``check`` returns the cleaned value, or None after appending an Issue. Text is whitespace-normalised and every
bound is enforced, so a value that passes is safe to render.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .errors import Issue
from .markdown import MarkdownError, https, source

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
NAME_PATTERN = r"[A-Za-z_][A-Za-z0-9_]{0,39}"
REFERENCE_KEY = "$data"  # the value {"$data": name} is replaced by the value of the data source called name
HTTPS_PATTERN = "^https://[^\\s<>\"'`()\\\\]{1,290}$"


@dataclass(frozen=True)
class Str:
    max_len: int = 200
    min_len: int = 1
    pattern: str | None = None
    required: bool = True
    default: Any = None
    description: str = ""

    def check(self, value, pointer, issues):
        if not isinstance(value, str):
            issues.append(Issue(pointer, "must be a string"))
            return None
        if _CONTROL.search(value):
            issues.append(Issue(pointer, "contains control characters"))
            return None
        cleaned = " ".join(value.split())
        if len(cleaned) < self.min_len:
            issues.append(Issue(pointer, "must not be empty"))
            return None
        if len(cleaned) > self.max_len:
            issues.append(Issue(pointer, "must be at most %d characters (got %d)" % (self.max_len, len(cleaned))))
            return None
        if self.pattern is not None and not re.fullmatch(self.pattern, cleaned):
            issues.append(Issue(pointer, "must match %s" % self.pattern))
            return None
        return cleaned

    def json_schema(self):
        out = {"type": "string", "minLength": self.min_len, "maxLength": self.max_len}
        if self.pattern is not None:
            out["pattern"] = self.pattern
        return out


@dataclass(frozen=True)
class Span:
    """A text fragment that keeps its leading and trailing spaces, so fragments can join into one sentence.

    Runs of whitespace inside the fragment collapse to one space, as in Str. A fragment of spaces alone becomes one.
    """

    max_len: int = 600
    required: bool = True
    default: Any = None
    description: str = ""

    def check(self, value, pointer, issues):
        if not isinstance(value, str):
            issues.append(Issue(pointer, "must be a string"))
            return None
        if _CONTROL.search(value):
            issues.append(Issue(pointer, "contains control characters"))
            return None
        if not value:
            issues.append(Issue(pointer, "must not be empty"))
            return None
        core = " ".join(value.split())
        if not core:
            return " "
        cleaned = (" " if value[0].isspace() else "") + core + (" " if value[-1].isspace() else "")
        if len(cleaned) > self.max_len:
            issues.append(Issue(pointer, "must be at most %d characters (got %d)" % (self.max_len, len(cleaned))))
            return None
        return cleaned

    def json_schema(self):
        return {"type": "string", "minLength": 1, "maxLength": self.max_len}


@dataclass(frozen=True)
class Int:
    minimum: int = 0
    maximum: int = 1_000_000
    required: bool = True
    default: Any = None
    description: str = ""

    def check(self, value, pointer, issues):
        if isinstance(value, bool) or not isinstance(value, int):
            issues.append(Issue(pointer, "must be a whole number"))
            return None
        if not self.minimum <= value <= self.maximum:
            issues.append(Issue(pointer, "must be between %d and %d (got %d)" % (self.minimum, self.maximum, value)))
            return None
        return value

    def json_schema(self):
        return {"type": "integer", "minimum": self.minimum, "maximum": self.maximum}


@dataclass(frozen=True)
class Num:
    minimum: float = 0.0
    maximum: float = 100.0
    required: bool = True
    default: Any = None
    description: str = ""

    def check(self, value, pointer, issues):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            issues.append(Issue(pointer, "must be a number"))
            return None
        if not self.minimum <= value <= self.maximum:
            issues.append(Issue(pointer, "must be between %g and %g" % (self.minimum, self.maximum)))
            return None
        return float(value)

    def json_schema(self):
        return {"type": "number", "minimum": self.minimum, "maximum": self.maximum}


@dataclass(frozen=True)
class Enum:
    choices: tuple = ()
    required: bool = True
    default: Any = None
    description: str = ""

    def check(self, value, pointer, issues):
        if value not in self.choices:
            issues.append(Issue(pointer, "must be one of %s" % ", ".join(str(c) for c in self.choices)))
            return None
        return value

    def json_schema(self):
        return {"type": "string", "enum": list(self.choices)}


@dataclass(frozen=True)
class Https:
    required: bool = True
    default: Any = None
    description: str = ""

    def check(self, value, pointer, issues):
        if not isinstance(value, str):
            issues.append(Issue(pointer, "must be a string"))
            return None
        try:
            return https(value)
        except MarkdownError as exc:
            issues.append(Issue(pointer, str(exc)))
            return None

    def json_schema(self):
        return {"type": "string", "pattern": HTTPS_PATTERN}


@dataclass(frozen=True)
class Source:
    """An image source: an https URL, or a relative path inside the repository."""

    required: bool = True
    default: Any = None
    description: str = ""

    def check(self, value, pointer, issues):
        if not isinstance(value, str):
            issues.append(Issue(pointer, "must be a string"))
            return None
        try:
            return source(value)
        except MarkdownError as exc:
            issues.append(Issue(pointer, str(exc)))
            return None

    def json_schema(self):
        return {"type": "string", "description": "https URL or relative repository path"}


@dataclass(frozen=True)
class Regex:
    required: bool = True
    default: Any = None
    description: str = ""

    def check(self, value, pointer, issues):
        if not isinstance(value, str):
            issues.append(Issue(pointer, "must be a string"))
            return None
        try:
            re.compile(value)
        except re.error as exc:
            issues.append(Issue(pointer, "not a valid regular expression: %s" % exc))
            return None
        return value

    def json_schema(self):
        return {"type": "string", "format": "regex"}


@dataclass(frozen=True)
class ListOf:
    item: Any = None
    minimum: int = 0
    maximum: int = 50
    required: bool = True
    default: Any = None
    description: str = ""

    def check(self, value, pointer, issues):
        if not isinstance(value, list):
            issues.append(Issue(pointer, "must be a list"))
            return None
        if not self.minimum <= len(value) <= self.maximum:
            issues.append(Issue(pointer, "must have between %d and %d items (got %d)"
                                % (self.minimum, self.maximum, len(value))))
            return None
        clean = []
        ok = True
        for index, element in enumerate(value):
            checked = self.item.check(element, "%s/%d" % (pointer, index), issues)
            if checked is None:
                ok = False
            else:
                clean.append(checked)
        return clean if ok else None

    def json_schema(self):
        return {"type": "array", "items": self.item.json_schema(), "minItems": self.minimum,
                "maxItems": self.maximum}


@dataclass(frozen=True)
class Obj:
    fields: dict = field(default_factory=dict)
    required: bool = True
    default: Any = None
    description: str = ""

    def check(self, value, pointer, issues):
        return validate_props(self.fields, value, pointer, issues)

    def json_schema(self):
        return object_schema(self.fields)


@dataclass(frozen=True)
class NamedMap:
    """An object whose keys are names and whose values share one spec, such as the data sources of a profile."""

    value: Any = None
    key_pattern: str = NAME_PATTERN
    maximum: int = 50
    required: bool = False
    default: Any = None
    description: str = ""

    def check(self, value, pointer, issues):
        if not isinstance(value, dict):
            issues.append(Issue(pointer, "must be an object"))
            return None
        if len(value) > self.maximum:
            issues.append(Issue(pointer, "must have at most %d entries (got %d)" % (self.maximum, len(value))))
            return None
        clean: dict = {}
        ok = True
        for key, item in value.items():
            where = "%s/%s" % (pointer, key)
            if not re.fullmatch(self.key_pattern, key):
                issues.append(Issue(where, "names must match %s" % self.key_pattern))
                ok = False
                continue
            checked = self.value.check(item, where, issues)
            if checked is None:
                ok = False
            else:
                clean[key] = checked
        return clean if ok else None

    def json_schema(self):
        return {"type": "object", "propertyNames": {"pattern": self.key_pattern},
                "additionalProperties": self.value.json_schema(), "maxProperties": self.maximum}


@dataclass(frozen=True)
class BlockList:
    """A list of component blocks. Nested lists accept Markdown components only."""

    minimum: int = 0
    maximum: int = 50
    nested: bool = False
    required: bool = True
    default: Any = None
    description: str = ""

    def check(self, value, pointer, issues):
        from .registry import validate_block_list  # imported here: the registry imports this module

        if not isinstance(value, list):
            issues.append(Issue(pointer, "must be a list of blocks"))
            return None
        if not self.minimum <= len(value) <= self.maximum:
            issues.append(Issue(pointer, "must have between %d and %d blocks" % (self.minimum, self.maximum)))
            return None
        return validate_block_list(value, pointer, issues, nested=self.nested)

    def json_schema(self):
        return {"type": "array", "items": {"type": "object"}, "minItems": self.minimum,
                "maxItems": self.maximum}


def is_reference(value: Any) -> bool:
    """True for a data reference such as {"$data": "weeks"}: the whole value comes from a named data source."""
    return isinstance(value, dict) and set(value) == {REFERENCE_KEY} and isinstance(value[REFERENCE_KEY], str)


def validate_props(specs: dict, props: Any, pointer: str, issues: list, *, deferred=frozenset()) -> dict | None:
    """Checks a props object against its specs. Returns the cleaned object with defaults applied, or None.

    A key in ``deferred`` may hold a data reference instead of a value, because the value does not exist until the
    profile is resolved. The reference is kept as it is; every other value is checked as usual.
    """
    before = len(issues)
    if not isinstance(props, dict):
        issues.append(Issue(pointer, "must be an object"))
        return None
    for key in props:
        if key not in specs:
            issues.append(Issue("%s/%s" % (pointer, key), "unknown property"))
    clean: dict = {}
    for key, spec in specs.items():
        where = "%s/%s" % (pointer, key)
        value = props.get(key)
        if value is None:
            if spec.required:
                issues.append(Issue(where, "is required"))
            elif spec.default is not None:
                clean[key] = spec.default
            continue
        if key in deferred and is_reference(value):
            clean[key] = value
            continue
        checked = spec.check(value, where, issues)
        if checked is not None:
            clean[key] = checked
    return clean if len(issues) == before else None


def object_schema(specs: dict) -> dict:
    properties = {}
    for key, spec in specs.items():
        entry = dict(spec.json_schema())
        if spec.description:
            entry["description"] = spec.description
        properties[key] = entry
    required = [key for key, spec in specs.items() if spec.required]
    return {"type": "object", "properties": properties, "required": required, "additionalProperties": False}
