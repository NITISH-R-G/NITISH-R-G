"""Command-line interface. Run as ``python -m readme_ui <command>``.

Commands: validate, generate, preview, init, add, components, registry. Every message is plain ASCII so it prints the
same on every console. A command writes only what it names, and nothing is ever deleted.
"""

from __future__ import annotations

import argparse
import copy
from pathlib import Path

from .build import build, write_build, write_preview
from .errors import BuildError, FontError, LayoutError, ReadmeUIError, ValidationError
from .examples import generic_profile
from .export import write_registry
from .profile import dump_profile, read_profile, resolve, validate_profile
from .registry import REGISTRY
from .stages import AUTHORED

EXIT_OK = 0
EXIT_INVALID = 1
EXIT_BUILD = 2


def _say(message: str) -> None:
    print(message.encode("ascii", "backslashreplace").decode("ascii"))


def _data_root(args) -> Path:
    """The folder that the profile's data files are read from: --data-root, or the current folder, as --out is."""
    return Path(args.data_root) if args.data_root else Path(".")


def _cmd_validate(args) -> int:
    data = read_profile(args.profile)
    _clean, issues = validate_profile(data, AUTHORED)
    if issues:
        for issue in issues:
            _say("error: %s" % issue)
        return EXIT_INVALID
    sources = len(data.get("data") or {})
    _say("OK: %d blocks, theme %s, %d data sources declared"
         % (len(data["blocks"]), data.get("theme", "monochrome"), sources))
    if args.resolve:
        _rendered, provenance = resolve(data, _data_root(args))
        for name in sorted(provenance):
            _say("resolved %s from %s at %s" % (name, provenance[name]["file"], provenance[name]["path"]))
        _say("OK: the resolved profile is valid for rendering")
    return EXIT_OK


def _cmd_generate(args) -> int:
    rendered, _provenance = resolve(read_profile(args.profile), _data_root(args))
    result = build(rendered, font_dir=args.font_dir)
    stale = write_build(result, args.out)
    _say("Wrote README.md and %d assets to %s" % (len(result.assets), args.out))
    for warning in result.warnings:
        _say("warning: %s" % warning)
    for name in stale:
        _say("note: %s is no longer produced by this profile; it was not deleted" % name)
    return EXIT_OK


def _cmd_preview(args) -> int:
    rendered, _provenance = resolve(read_profile(args.profile), _data_root(args))
    result = build(rendered, font_dir=args.font_dir)
    write_build(result, args.out)
    page = write_preview(result, args.out)
    _say("Preview written to %s" % page)
    return EXIT_OK


def _cmd_init(args) -> int:
    target = Path(args.path)
    if target.exists() and not args.force:
        _say("error: %s already exists; pass --force to replace it" % target)
        return EXIT_INVALID
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(dump_profile(generic_profile()).encode("utf-8"))
    _say("Wrote a starter profile to %s" % target)
    return EXIT_OK


def _cmd_add(args) -> int:
    if args.component not in REGISTRY:
        _say("error: unknown component %r; run the components command to list them" % args.component)
        return EXIT_INVALID
    path = Path(args.profile)
    data = read_profile(path)
    block = {"component": args.component, "props": copy.deepcopy(REGISTRY[args.component].example)}
    if args.id:
        block["id"] = args.id
    data.setdefault("blocks", []).append(block)
    _clean, issues = validate_profile(data)
    if issues:
        for issue in issues:
            _say("error: %s" % issue)
        _say("nothing was written")
        return EXIT_INVALID
    path.write_bytes(dump_profile(data).encode("utf-8"))
    _say("Added %s as block %d in %s" % (args.component, len(data["blocks"]), path))
    return EXIT_OK


def _cmd_components(args) -> int:
    for name in sorted(REGISTRY):
        comp = REGISTRY[name]
        _say("%-24s family %s  %-8s variants: %-26s animations: %s"
             % (name, comp.family, comp.kind, ", ".join(comp.variants), ", ".join(comp.animations)))
    return EXIT_OK


def _cmd_registry(args) -> int:
    if args.write:
        written = write_registry(args.root)
        _say("Wrote %d files under %s" % (len(written), args.root))
    else:
        _say("%d components. Add --write to regenerate registry.json and schemas/." % len(REGISTRY))
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="readme-ui",
                                     description="Compose GitHub README blocks from typed components.")
    sub = parser.add_subparsers(dest="command", required=True)

    cmd = sub.add_parser("validate", help="check the authored profile and list every problem")
    cmd.add_argument("profile")
    cmd.add_argument("--resolve", action="store_true",
                     help="also read the declared data and check the resolved profile for rendering")
    cmd.add_argument("--data-root", default=None,
                     help="folder that the data files are read from (default: the folder of the profile)")
    cmd.set_defaults(handler=_cmd_validate)

    cmd = sub.add_parser("generate", help="write README.md and its SVG assets")
    cmd.add_argument("profile")
    cmd.add_argument("--out", default=".", help="folder to write into (default: current folder)")
    cmd.add_argument("--font-dir", default=None, help="folder of licensed font files (default: bundled Montserrat)")
    cmd.add_argument("--data-root", default=None,
                     help="folder that the data files are read from (default: the folder of the profile)")
    cmd.set_defaults(handler=_cmd_generate)

    cmd = sub.add_parser("preview", help="write the README, assets and preview.html for a visual check")
    cmd.add_argument("profile")
    cmd.add_argument("--out", default="preview")
    cmd.add_argument("--font-dir", default=None)
    cmd.add_argument("--data-root", default=None,
                     help="folder that the data files are read from (default: the folder of the profile)")
    cmd.set_defaults(handler=_cmd_preview)

    cmd = sub.add_parser("init", help="write a starter profile based on the fictional example")
    cmd.add_argument("path", nargs="?", default="profile.json")
    cmd.add_argument("--force", action="store_true", help="replace the file if it exists")
    cmd.set_defaults(handler=_cmd_init)

    cmd = sub.add_parser("add", help="append a component to a profile, using its example props")
    cmd.add_argument("profile")
    cmd.add_argument("component")
    cmd.add_argument("--id", default=None, help="optional block id, used for navigation links")
    cmd.set_defaults(handler=_cmd_add)

    cmd = sub.add_parser("components", help="list every component")
    cmd.set_defaults(handler=_cmd_components)

    cmd = sub.add_parser("registry", help="export registry.json and the JSON Schemas")
    cmd.add_argument("--write", action="store_true")
    cmd.add_argument("--root", default=".")
    cmd.set_defaults(handler=_cmd_registry)
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.handler(args)
    except ValidationError as exc:
        for issue in exc.issues:
            _say("error: %s" % issue)
        return EXIT_INVALID
    except (BuildError, FontError, LayoutError, ReadmeUIError) as exc:
        _say("error: %s" % exc)
        return EXIT_BUILD
