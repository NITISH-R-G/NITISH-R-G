"""Write the native ASCII STL models to assets/profile/models/ and a size manifest.

Reads assets/profile/data/activity.json (run fetch_data.py first). Prints facet counts
and byte sizes so the README byte budget is visible before anything is embedded.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import models  # noqa: E402
from lib.stl import byte_length  # noqa: E402

REPO = HERE.parents[1]
OUT = REPO / "assets" / "profile" / "models"
DATA = REPO / "assets" / "profile" / "data" / "activity.json"


def main() -> int:
    activity = json.loads(DATA.read_text(encoding="utf-8"))
    weeks = activity["lastYear"]["weeks"]
    # Only data-driven models are built: a 3D model must encode real data. The hero already shows
    # the name, so an extruded copy of it would add nothing.
    builds = {
        "contribution-skyline": models.skyline(weeks),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    report = {}
    for name, mesh in builds.items():
        text, facets = mesh.to_ascii()
        (OUT / f"{name}.stl").write_text(text, encoding="ascii", newline="\n")
        report[name] = {"facets": facets, "bytes": byte_length(text)}
    report["_total_bytes"] = sum(v["bytes"] for v in report.values())
    (OUT / "manifest.json").write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8", newline="\n")
    for name, values in report.items():
        print(name, values)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
