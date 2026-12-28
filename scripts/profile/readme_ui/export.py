"""Machine-readable exports: registry.json and JSON Schemas for the profile format and for every component's props."""

from __future__ import annotations

import json
from pathlib import Path

from ._version import __version__
from .markdown import ANCHOR_PATTERN
from .motion import ANIMATIONS
from .profile import ASSET_DIR_PATTERN, PROFILE_SCHEMA
from .registry import ALIGNMENTS, REGISTRY
from .schema import HTTPS_PATTERN, object_schema
from .stages import DATA_SECTION
from .tokens import PRESETS

SCHEMA_DRAFT = "https://json-schema.org/draft/2020-12/schema"


def component_schema(name: str) -> dict:
    comp = REGISTRY[name]
    return {"$schema": SCHEMA_DRAFT, "$id": "readme-ui/component/%s" % name, "title": name,
            "description": comp.summary, **object_schema(comp.props)}


def profile_schema() -> dict:
    block = {
        "type": "object",
        "required": ["component"],
        "additionalProperties": False,
        "properties": {
            "component": {"enum": sorted(REGISTRY)},
            "id": {"type": "string", "pattern": ANCHOR_PATTERN},
            "props": {"type": "object"},
            "variant": {"type": "string"},
            "animation": {"enum": list(ANIMATIONS)},
            "link": {"type": "string", "pattern": HTTPS_PATTERN},
            "align": {"enum": list(ALIGNMENTS)},
        },
    }
    rule = {"type": "object", "required": ["name", "pattern"], "additionalProperties": False,
            "properties": {"name": {"type": "string"}, "pattern": {"type": "string"}}}
    return {
        "$schema": SCHEMA_DRAFT,
        "$id": PROFILE_SCHEMA,
        "title": "readme-ui profile",
        "type": "object",
        "required": ["schema", "blocks"],
        "additionalProperties": False,
        "properties": {
            "schema": {"const": PROFILE_SCHEMA},
            "theme": {"enum": list(PRESETS)},
            "asset_dir": {"type": "string", "pattern": ASSET_DIR_PATTERN},
            "privacy": {"type": "object", "additionalProperties": False,
                        "properties": {"rules": {"type": "array", "items": rule, "maxItems": 20}}},
            "data": DATA_SECTION.json_schema(),
            "blocks": {"type": "array", "minItems": 1, "maxItems": 60, "items": block},
        },
    }


def registry_document() -> dict:
    components = []
    for name in sorted(REGISTRY):
        comp = REGISTRY[name]
        components.append({
            "name": name,
            "family": comp.family,
            "kind": comp.kind,
            "summary": comp.summary,
            "variants": list(comp.variants),
            "animations": list(comp.animations),
            "dynamic": list(comp.dynamic),
            "example": comp.example,
            "schema": "schemas/components/%s.schema.json" % name,
        })
    return {"version": __version__, "profile_schema": "schemas/profile.schema.json", "components": components}


def _dump(data) -> str:
    return json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def write_registry(root) -> list:
    """Writes registry.json and schemas/ under ``root``. Returns the written paths, relative to ``root``."""
    base = Path(root)
    (base / "schemas" / "components").mkdir(parents=True, exist_ok=True)
    written = []

    def emit(relative: str, data) -> None:
        (base / relative).write_bytes(_dump(data).encode("utf-8"))
        written.append(relative)

    emit("registry.json", registry_document())
    emit("schemas/profile.schema.json", profile_schema())
    for name in sorted(REGISTRY):
        emit("schemas/components/%s.schema.json" % name, component_schema(name))
    return written
