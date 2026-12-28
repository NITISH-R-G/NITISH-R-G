"""Builds the profile README and its drawings with readme-ui.

profile/profile.json holds the words, the layout and the data declarations. The figures and lists come from the public
GitHub data that fetch_data.py writes to assets/profile/data/. readme_ui resolves each declared source from that folder
and then renders the result. The readme_ui package beside this file is a vendored copy of the library.
The build writes README.md and the drawings under assets/readme-ui/. Drawings from an earlier build that this one no
longer produces are reported, not deleted. Nothing is written if a check fails.

Run from the repository root:  python scripts/profile/build_profile.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))  # the vendored readme_ui package

from plates import artwork
from achievements import bind
from readme_ui import build, write_build  # noqa: E402
from readme_ui.errors import ReadmeUIError, ValidationError  # noqa: E402
from readme_ui.profile import read_profile, resolve  # noqa: E402

PROFILE = REPO / "profile" / "profile.json"
GITHUB_MARKDOWN_LIMIT = 512 * 1024
ATTRIBUTE_PATH = re.compile(r'(?:src|srcset)="([^"]+)"')


def missing_images(result) -> list:
    """Local images the README points at must exist: either a drawing this build writes, or a file already in the repo."""
    missing = []
    for ref in sorted(set(ATTRIBUTE_PATH.findall(result.readme))):
        if ref.startswith("https://") or ref in result.assets:
            continue
        if not (REPO / ref).is_file():
            missing.append(ref)
    return missing


def main() -> int:
    try:
        rendered, _provenance = resolve(bind(REPO,read_profile(PROFILE)), REPO)
    except ValidationError as exc:
        for issue in exc.issues:
            print("error: %s" % issue, file=sys.stderr)
        print("nothing was written", file=sys.stderr)
        return 1
    try:
        result = build(rendered, stills=True)
        result.assets.update(artwork(REPO, rendered, reuse_static="--reuse-static" in sys.argv))
    except ReadmeUIError as exc:
        print("build failed: %s" % exc, file=sys.stderr)
        return 1
    missing = missing_images(result)
    if missing:
        print("local images missing: %s" % ", ".join(missing), file=sys.stderr)
        return 1
    # The public profile prefixes IDs and does not resolve bare hash links like the repo viewer.
    result.readme = re.sub(r'href="#([a-z][a-z0-9-]*)"', r'href="#user-content-\1"', result.readme)
    stale = write_build(result, REPO)
    size = len(result.readme.encode("utf-8"))
    references = set(ATTRIBUTE_PATH.findall(result.readme))
    local = [ref for ref in references if not ref.startswith("https://")]
    print("wrote README.md: %d bytes (%.1f%% of the 512 KiB limit); %d drawings; image references: %d, local: %d"
          % (size, 100 * size / GITHUB_MARKDOWN_LIMIT, len(result.assets), len(references), len(local)))
    for warning in result.warnings:
        print("warning: %s" % warning)
    for name in stale:
        print("stale drawing, not deleted: %s" % name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
