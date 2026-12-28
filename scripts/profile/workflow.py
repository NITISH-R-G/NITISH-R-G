"""Regenerate the local Actions definition."""

from pathlib import Path
from readme_ui.refresh import workflow


def definition():
    return workflow(
        minute=17,
        hour=5,
        interval=24,
        script="scripts/profile/refresh.py",
        outputs=("README.md", "assets/profile", "assets/readme-ui"),
        lock="scripts/profile/linux.lock",
        node_dir="scripts/profile/shieldcn",
    )


if __name__ == "__main__":
    path = Path(__file__).resolve().parents[2] / ".github/workflows/profile-assets.yml"
    path.write_text(definition(), encoding="utf8", newline="\n")
