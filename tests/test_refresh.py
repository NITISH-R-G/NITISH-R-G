"""Offline integration tests. Use a scratch index only, never commit or push."""

from pathlib import Path
import json
from tempfile import TemporaryDirectory
import subprocess
import sys
from unittest import TestCase, main
from unittest.mock import patch
from datetime import datetime, timezone
import copy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/profile"))
import refresh
import fetch_data
import workflow


class Refresh(TestCase):
    def test_failure_preserves_snapshot(self):
        files = [
            ROOT / "README.md",
            *(ROOT / "assets/profile/data").glob("*.json"),
            *(ROOT / "assets/profile/models").glob("*"),
            *(ROOT / "assets/readme-ui").glob("calendar.*.svg"),
        ]
        previous = {p: p.read_bytes() for p in files}

        def fail(cmd, **kw):
            self.assertTrue(cmd[1].endswith("fetch_data.py"))
            (kw["cwd"] / refresh.DATA / "activity.json").write_bytes(
                b"partial snapshot"
            )
            raise subprocess.CalledProcessError(1, cmd)

        with patch("refresh.subprocess.run", side_effect=fail), self.assertRaises(
            subprocess.CalledProcessError
        ):
            with TemporaryDirectory() as tmp:
                refresh.pipeline(Path(tmp))
        self.assertEqual(previous, {p: p.read_bytes() for p in files})

    def test_malformed_svg(self):

        with TemporaryDirectory() as d:
            target = Path(d)
            (target / "assets").mkdir()
            (target / "assets/bad.svg").write_text("<svg><path></svg>")
            (target / "README.md").write_text(
                'https://shieldcn.dev/ <img src="assets/bad.svg">'
            )
            with self.assertRaises(refresh.ET.ParseError):
                refresh.validate(target)

    def test_interrupted_promotion(self):
        from readme_ui.reliability import Monitor

        real = refresh.save
        with TemporaryDirectory() as tmp:
            root = Path(tmp)

            def fake(stage, *a):
                for f in ("a", "b"):
                    (stage / f).write_bytes(b"new")
                return [Path("a"), Path("b")]

            def interrupt(dest, value):
                if dest.name == "b" and value == b"new":
                    raise KeyboardInterrupt()
                return real(dest, value)

            (root / "a").write_bytes(b"previous")
            with patch.object(refresh, "ROOT", root), patch.object(
                refresh, "pipeline", side_effect=fake
            ), patch.object(refresh, "save", side_effect=interrupt), self.assertRaises(
                KeyboardInterrupt
            ):
                refresh._refresh(Monitor(root / "state"))
            self.assertEqual((root / "a").read_bytes(), b"previous")
            self.assertFalse((root / "b").exists())

    def test_partial_github_failure(self):
        from readme_ui.reliability import Monitor
        from readme_ui.hackerrank import merge

        real = subprocess.run

        def failing(cmd, **kw):
            if cmd[1].endswith("fetch_data.py"):
                (kw["cwd"] / refresh.DATA / "activity.json").write_bytes(b"truncated")
                raise subprocess.CalledProcessError(75, cmd)
            return real(cmd, **kw)

        def new_achievement(cfg, old, monitor, **kwargs):
            row = dict(old["results"][0], edition="2026-01", rank=1)
            return merge(
                old,
                dict(version=1, username=cfg["username"], results=[row]),
                cfg["username"],
            )[0]

        with TemporaryDirectory() as tmp, patch(
            "refresh.subprocess.run", side_effect=failing
        ), patch("refresh.collect", side_effect=new_achievement):
            stage = Path(tmp)
            monitor = Monitor(stage / "report")
            refresh.pipeline(stage, monitor=monitor)
            self.assertEqual(
                monitor.report["providers"]["github"]["data"], "stale_valid"
            )
            self.assertEqual(
                (stage / refresh.DATA / "activity.json").read_bytes(),
                fetch_data.OUT.read_bytes(),
            )
            self.assertIn(
                "Best rank #1 across 6 editions",
                (stage / "README.md").read_text("utf8"),
            )
            self.assertNotIn(
                "Best rank #1 across 6 editions", (ROOT / "README.md").read_text("utf8")
            )

    def test_viewer_visibility(self):
        visible = fetch_data.visible_restricted
        self.assertIsNone(visible({}))
        self.assertIsNone(visible({"hasAnyRestrictedContributions":False,"restrictedContributionsCount":0}))
        self.assertEqual(visible({"hasAnyRestrictedContributions":True,"restrictedContributionsCount":8}),8)
        with self.assertRaises(ValueError):
            visible({"hasAnyRestrictedContributions":True,"restrictedContributionsCount":0})

    def test_profile(self):
        a = json.loads(fetch_data.OUT.read_bytes())
        l = json.loads(fetch_data.LANGUAGES_OUT.read_bytes())
        y = a["lastYear"]
        self.assertEqual(sum(y["daily"].values()), sum(map(sum, y["weeks"])))
        self.assertEqual(sum(y["monthly"].values()), y["totalContributions"])
        self.assertEqual(a["stats"]["public"], len(a["repositories"]))
        self.assertEqual(
            l["repositories"], sum(not r["fork"] for r in a["repositories"].values())
        )
        other = copy.deepcopy(a)
        other["fetchedAt"] = "later"
        other["lifetimeCommits"]["points"][-1]["date"] = "later"
        self.assertEqual(fetch_data.signature(a, l), fetch_data.signature(other, l))
        other["stats"]["followers"] += 1
        self.assertNotEqual(fetch_data.signature(a, l), fetch_data.signature(other, l))
        other["lastYear"]["restrictedContributions"] = None
        self.assertIn("unavailable", fetch_data.display(other)["restricted"])
        other["lastYear"]["restrictedContributions"] = 0
        self.assertIn("0 restricted", fetch_data.display(other)["restricted"])
        other["repositories"] = {
            "campaign-intelligence-agent": next(iter(other["repositories"].values()))
        }
        self.assertNotIn("Not listed", fetch_data.display(other)["project1"])
        other["lastYear"]["lastDay"] = "2027-02-01"
        self.assertIn("Completed", fetch_data.display(other)["auric"])
        self.assertNotIn("Intern", fetch_data.display(other)["subtitle"])
        refresh.validate(ROOT)

    @patch("readme_ui.hackerrank.directory", side_effect=ValueError, new_callable=None)
    def test_incremental_change_in_isolation(self, directory):
        real_run = subprocess.run
        invoked = []

        def inject(cmd, **kw):
            invoked.append(Path(cmd[1]).name)
            if cmd[1].endswith("fetch_data.py"):
                path = kw["cwd"] / refresh.DATA / "activity.json"
                a = json.loads(path.read_bytes())
                a["stats"]["followers"] += 1
                a["display"] = fetch_data.display(a)
                path.write_text(json.dumps(a), encoding="utf8")
                return
            return real_run(cmd, **kw)

        old = json.loads(fetch_data.OUT.read_bytes())["stats"]["followers"]
        with TemporaryDirectory() as temp, patch(
            "refresh.subprocess.run", side_effect=inject
        ):
            stage = Path(temp)
            refresh.pipeline(stage)
            self.assertEqual(invoked, ["fetch_data.py", "build_profile.py"])
            self.assertIn(
                str(old + 1) + " followers", (stage / "README.md").read_text("utf8")
            )
            for file in (
                "assets/readme-ui/portrait.light.svg",
                "assets/profile/models/contribution-skyline.stl",
                "assets/profile/charts/commit-history.light.svg",
            ):
                self.assertEqual(
                    refresh.hash_file(stage / file), refresh.hash_file(ROOT / file)
                )
        self.assertEqual(
            json.loads(fetch_data.OUT.read_bytes())["stats"]["followers"], old
        )

    def test_reject_private(self):
        with patch(
            "fetch_data.graphql",
            return_value={
                "user": {
                    "repositories": {"nodes": [{"name": "ignored", "isPrivate": True}]}
                }
            },
        ):
            with self.assertRaises(ValueError):
                fetch_data.repositories("id", datetime.now(timezone.utc).date())

    def test_workflow_and_patch(self):
        text = (ROOT / ".github/workflows/profile-assets.yml").read_text()
        self.assertEqual(text, workflow.definition())
        self.assertIn('cron: "17 5 * * *"', text)
        self.assertNotIn("push:", text)
        with TemporaryDirectory() as tmp:

            def git(*args, **kw):
                return subprocess.run(
                    ["git", "-c", "core.autocrlf=false", *args],
                    cwd=tmp,
                    capture_output=True,
                    **kw
                )

            git("init", "-q", check=True)
            p = Path(tmp) / "README.md"
            p.write_bytes(b"refreshed\n")
            git("add", "--", "README.md", check=True)
            diff = git(
                "diff", "--cached", "--binary", "--no-renames", check=True
            ).stdout
            (Path(tmp) / "profile.patch").write_bytes(diff)
            git("rm", "-f", "README.md", check=True)
            git("apply", "--index", "profile.patch", check=True)
            self.assertEqual(p.read_bytes(), b"refreshed\n")
            cmd = [
                "diff",
                "--cached",
                "--quiet",
                "--",
                ".",
                ":(exclude)README.md",
                ":(exclude)assets/profile",
                ":(exclude)assets/readme-ui",
            ]
            self.assertEqual(git(*cmd).returncode, 0)
            git("add", "profile.patch", check=True)
            self.assertEqual(git(*cmd).returncode, 1)


if __name__ == "__main__":
    main()
