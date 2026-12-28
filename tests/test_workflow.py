"""Exercise the generated shell with simulated commands. No actual Git writes or network."""

from pathlib import Path
from unittest import TestCase, main
import subprocess, shutil, sys, os, textwrap
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
YAML = (ROOT / ".github/workflows/profile-assets.yml").read_text()


def shell(script):
    bash = shutil.which("bash")
    if os.name == "nt":
        git = Path(shutil.which("git"))
        bash = git.parents[1] / "bin" / "bash.exe"
    with TemporaryDirectory() as cwd:
        return subprocess.run(
            [bash, "--noprofile", "--norc", "-se"],
            input="sleep() { :; }\n" + script + "\n",
            capture_output=True,
            text=True,
            cwd=cwd,
            timeout=10,
        )


class Workflow(TestCase):
    def test_dependency_retry(self):
        code = textwrap.dedent(
            YAML.split("Install dependencies\n        run: |\n")[1].split(
                "      - name:"
            )[0]
        )
        for success in (True, False):
            fake = """attempt=0
python() { ((attempt+=1)); echo pip; [ "$attempt" -ge LIMIT ]; }
npm() { echo npm; }
""".replace("LIMIT", "2" if success else "4")
            r = shell(fake + code)
            self.assertEqual(r.returncode == 0, success, r.stderr)
            self.assertEqual(
                r.stdout.split(), ["pip", "pip", "npm"] if success else ["pip"] * 3
            )

    def test_publish_simulation(self):
        body = (
            "for attempt in 1 2 3; do"
            + YAML.split("for attempt in 1 2 3; do", 1)[1].split("  health:", 1)[0]
        )
        fake = """
n=0
git() {
  echo "$1"
  case "$1" in
    fetch) ((n+=1)); return 0 ;;
    merge-base) [ "$3" != HEAD ] ;;
    diff) [ "$MODE" != conflict ] ;;
    rebase) return 0 ;;
    push) [ "$n" -ge 2 ] && [ "$MODE" != offline ] ;;
    *) return 90 ;;
  esac
}
"""
        for mode, expected in [("race", 2), ("offline", 3), ("conflict", 0)]:
            r = shell(
                "MODE="
                + mode
                + "\nGITHUB_SHA=base\nGITHUB_REF_NAME=main\n"
                + fake
                + body
            )
            self.assertEqual(r.returncode == 0, mode == "race", r.stderr)
            self.assertEqual(r.stdout.split().count("push"), expected)
        self.assertNotIn("--force", body)

    def test_actions_pinned(self):
        import re

        actions = re.findall(r"uses: ([^\s]+)", YAML)
        self.assertTrue(actions)
        for action in actions:
            self.assertRegex(action, r"@[0-9a-f]{40}$")
        self.assertEqual(YAML.count("contents: write"), 1)
        self.assertNotIn("continue-on-error", YAML)


if __name__ == "__main__":
    main()
