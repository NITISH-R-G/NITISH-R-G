"""The profile envelope: schema, defaults, data sources, and checks that span blocks.

A profile is one JSON document: the schema id, a theme preset, the asset directory, optional privacy rules, optional
named data sources, and the ordered blocks that make up the README. Validation runs in two passes. Structural problems
are reported first; the checks that need a valid structure (duplicate ids, navigation targets, placeholders) run only
when the structure is sound.

``validate_profile`` checks one stage at a time (see stages.py). ``resolve`` takes an authored profile through the
remaining stages to the input the renderer accepts.
"""

from __future__ import annotations

import json
from pathlib import Path

from .errors import Issue, ValidationError
from .schema import BlockList, Enum, ListOf, Obj, Regex, Str, validate_props
from .stages import (AUTHORED, DATA_SECTION, PLACEHOLDER, RENDER, STAGES, authored_scope, load_source, render_scope,
                     strings, substitute)
from .tokens import PRESETS

PROFILE_SCHEMA = "readme-ui/profile@1"
DEFAULT_ASSET_DIR = "assets/readme-ui"
ASSET_DIR_PATTERN = r"[A-Za-z0-9._/-]{1,120}"

ENVELOPE = {
    "schema": Enum((PROFILE_SCHEMA,)),
    "theme": Enum(PRESETS, required=False, default="monochrome"),
    "asset_dir": Str(max_len=120, pattern=ASSET_DIR_PATTERN, required=False, default=DEFAULT_ASSET_DIR),
    "privacy": Obj({"rules": ListOf(Obj({"name": Str(max_len=60), "pattern": Regex()}), minimum=0, maximum=20,
                                    required=False)}, required=False),
    "data": DATA_SECTION,
    "blocks": BlockList(minimum=1, maximum=60),
}


def _check_placeholders(data, stage: str, issues: list) -> None:
    """Every placeholder must name a declared source (authored), or must already be gone (renderer input)."""
    if not isinstance(data, dict):
        return
    section = data.get("data")
    names = set(section) if isinstance(section, dict) else set()
    body = {key: value for key, value in data.items() if key != "data"}
    for pointer, text in strings(body):
        for match in PLACEHOLDER.finditer(text):
            if stage == RENDER:
                issues.append(Issue(pointer, "%s is not resolved; resolve the profile before rendering it"
                                    % match.group(0)))
            elif match.group(1) not in names:
                issues.append(Issue(pointer, "no data source named %r; declare it in data" % match.group(1)))


def validate_profile(data, stage: str = AUTHORED):
    """Checks a profile for one stage. Returns (clean profile, issues); the clean profile is None whenever an issue was found.

    AUTHORED accepts a data reference in a dynamic prop, and a placeholder in text, when the profile declares the name.
    Every literal value is checked exactly as RENDER checks it. RENDER accepts renderer input only: a reference or a
    placeholder left in the profile is an issue.
    """
    if stage not in STAGES:
        raise ValueError("stage must be one of: %s" % ", ".join(STAGES))
    issues: list = []
    section = data.get("data") if isinstance(data, dict) else None
    declared = section if isinstance(section, dict) else {}
    with authored_scope(declared) if stage == AUTHORED else render_scope():
        clean = validate_props(ENVELOPE, data, "", issues)
    # Placeholders are checked on the raw document, so every problem is reported even when a block is invalid.
    _check_placeholders(data, stage, issues)
    if issues or clean is None:
        return None, issues
    asset_dir = clean["asset_dir"]
    if asset_dir.startswith("/") or ".." in asset_dir.split("/"):
        issues.append(Issue("/asset_dir", "must be a relative path without '..'"))
    for name, spec in (clean.get("data") or {}).items():
        if spec["file"].startswith("/") or ".." in spec["file"].split("/"):
            issues.append(Issue("/data/%s/file" % name, "must be a relative path without '..'"))
    ids: dict = {}
    for index, block in enumerate(clean["blocks"]):
        block_id = block.get("id")
        if block_id is None:
            continue
        if block_id in ids:
            issues.append(Issue("/blocks/%d/id" % index,
                                "duplicate id %r (first used at /blocks/%d)" % (block_id, ids[block_id])))
        else:
            ids[block_id] = index
    for index, block in enumerate(clean["blocks"]):
        if block["component"] != "section-navigation":
            continue
        for position, item in enumerate(block["props"]["items"]):
            if item["anchor"] not in ids:
                issues.append(Issue("/blocks/%d/props/items/%d/anchor" % (index, position),
                                    "no block has the id %r" % item["anchor"]))
    return (None if issues else clean), issues


def parse_profile(data, stage: str = AUTHORED) -> dict:
    """Validates a profile for one stage and returns the clean version. Raises ValidationError listing every problem found."""
    clean, issues = validate_profile(data, stage)
    if issues:
        raise ValidationError(issues)
    return clean


def resolve(profile, root=".") -> tuple:
    """Takes an authored profile through stages 2 to 4 and returns (renderer input, provenance).

    Each declared data source is read from ``root`` (stage 3), the references and placeholders are replaced by the values
    (stage 4), and the result is validated for RENDER. Provenance maps each source name to the file and path it came
    from. Raises ValidationError, naming the pointer of the failing part, when any stage fails. An authored profile
    needs no data files until this is called.
    """
    clean, issues = validate_profile(profile, AUTHORED)
    if issues:
        raise ValidationError(issues)
    sources: dict = {}
    load_issues: list = []
    for name, spec in (clean.get("data") or {}).items():
        source = load_source(name, spec, root, load_issues)
        if source is not None:
            sources[name] = source
    if load_issues:
        raise ValidationError(load_issues)
    body = {key: value for key, value in clean.items() if key != "data"}
    substitute_issues: list = []
    filled = substitute(body, sources, substitute_issues)
    if substitute_issues:
        raise ValidationError(substitute_issues)
    rendered, issues = validate_profile(filled, RENDER)
    if issues:
        raise ValidationError(issues)
    provenance = {name: {"file": source.file, "path": source.path} for name, source in sources.items()}
    return rendered, provenance


def read_profile(path) -> dict:
    """Reads a profile file. JSON errors are reported as validation issues, with the line and column."""
    path = Path(path)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ValidationError([Issue("", "file not found: %s" % path.name)])
    except json.JSONDecodeError as exc:
        raise ValidationError([Issue("", "not valid JSON (line %d, column %d): %s" % (exc.lineno, exc.colno, exc.msg))])


def dump_profile(data) -> str:
    """Stable JSON text for a profile: two-space indent, UTF-8 characters kept, LF line endings."""
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
