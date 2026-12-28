"""Stage all outputs away from the last good build. Never call git or publish."""

from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from hashlib import sha256
import argparse
import json
import os
import re
import shutil
import subprocess
import sys

from readme_ui.refresh import save, digest, Unavailable
from readme_ui.reliability import (
    Monitor,
    IntegrityError,
    exclusive,
    write,
    DOWN,
    INVALID,
)
from readme_ui.hackerrank import collect, reviewed, authorized_export

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = Path("scripts/profile")
DATA = Path("assets/profile/data")
STATE = DATA / "build.json"


def hash_file(p):
    data = p.read_bytes()
    if p.suffix not in (".ttf", ".png", ".jpeg", ".webp", ".gif"):
        data = data.replace(b"\r\n", b"\n")
    return sha256(data).hexdigest()


def fingerprint(root):
    roots = ["profile", "fonts", "assets/evidence", "scripts/profile"]

    def files(folder):
        for base, dirs, names in os.walk(root / folder):
            dirs[:] = sorted(
                d
                for d in dirs
                if d not in {"node_modules", "__pycache__", "dist", ".raw"}
            )
            for name in sorted(names):
                yield Path(base) / name

    return digest(
        {
            p.relative_to(root).as_posix(): hash_file(p)
            for folder in roots
            for p in files(folder)
            if p.suffix not in (".pyc", ".md", ".txt")
        }
    )


def validate(folder):
    md = (folder / "README.md").read_text("utf8")
    if len(md.encode()) > 512 * 1024 or "{{data." in md:
        raise ValueError("Invalid Markdown")
    refs = re.findall(r'(?:srcset|src)="([^"]+)"', md)
    if not refs or "https://shieldcn.dev/" not in md:
        raise ValueError("Missing references")
    for ref in refs:
        if ref.startswith("https://"):
            continue
        path = folder / ref
        if (
            not path.resolve().is_relative_to(folder.resolve() / "assets")
            or not path.is_file()
        ):
            raise ValueError("Missing asset")
        if path.suffix == ".svg":
            doc = ET.parse(path).getroot()
            if doc.tag.split("}")[-1] != "svg" or not len(doc):
                raise IntegrityError("Invalid drawing")
    mesh = (folder / "assets/profile/models/contribution-skyline.stl").read_text()
    embedded = re.search(r"\x60{3}stl\s*(.*?)\x60{3}", md, re.S)
    if (
        not embedded
        or embedded[1].strip().replace("activity-skyline", "contribution-skyline")
        != mesh.strip()
    ):
        raise ValueError("Mismatched skyline")


def pipeline(stage, offline=False, force=False, monitor=None):
    if monitor is None:
        monitor = Monitor(stage / "status.json")
    for folder in (
        "profile",
        "fonts",
        "assets/evidence",
        "assets/profile",
        "assets/readme-ui",
        "scripts/profile",
    ):
        shutil.copytree(
            ROOT / folder,
            stage / folder,
            ignore=shutil.ignore_patterns(
                "__pycache__", "node_modules", "dist", ".raw"
            ),
        )

    def run(*cmd, cwd=stage, network=False):
        env = os.environ.copy()
        env["PYTHONUTF8"] = "1"
        env["PROFILE_DIAGNOSTICS"] = "1"
        env["GH_PROMPT_DISABLED"] = "1"
        for variable in list(env):
            if variable.startswith("HR_EXPORT_"):
                env.pop(variable)
        if not network:
            for k in ("GITHUB_TOKEN", "GH_TOKEN"):
                env.pop(k, None)
        subprocess.run(cmd, cwd=cwd, env=env, check=True, stdout=subprocess.DEVNULL)

    def python(script):
        run(sys.executable, str(SCRIPTS / script), network=script == "fetch_data.py")

    def read(name):
        return json.loads((stage / DATA / name).read_bytes())

    saved = (read("activity.json"), read("languages.json"))

    def fetch_github():
        try:
            python("fetch_data.py")
        except subprocess.CalledProcessError as exc:
            if exc.returncode == 75:
                raise Unavailable() from None
            if exc.returncode == 65:
                raise ValueError("Invalid GitHub payload") from None
            raise
        a, l = read("activity.json"), read("languages.json")
        y = a["lastYear"]
        if (
            a["login"] != saved[0]["login"]
            or not a["repositories"]
            or not l["top"]
            or y["totalContributions"] != sum(map(sum, y["weeks"]))
            or not y["daily"]
            or any(
                a["stats"][k] == 0 and saved[0]["stats"][k] > 0
                for k in ("public", "followers", "pr")
            )
        ):
            raise ValueError("Incomplete snapshot")
        return a, l

    activity, lang = monitor.call(
        "github",
        fetch_github,
        offline=offline,
        attempts=1,
        fallback=saved,
        previous=saved[0]["fetchedAt"],
    )
    from fetch_data import display

    gh = monitor.report["providers"]["github"]
    gh["calendar_total"] = activity["lastYear"]["totalContributions"]
    gh["restricted_aggregate"] = activity["lastYear"]["restrictedContributions"]
    gh["snapshot_at"] = activity["fetchedAt"]
    gh["viewer"] = (
        "repository" if os.environ.get("GITHUB_ACTIONS") == "true" else "local"
    )
    if (
        gh["restricted_aggregate"] is None
        and saved[0]["lastYear"]["restrictedContributions"]
    ):
        print(
            "::warning::Restricted contribution aggregate unavailable to this viewer. Count omitted."
        )
    if activity is saved[0]:
        for key in ("activity.json", "languages.json"):
            shutil.copyfile(ROOT / DATA / key, stage / DATA / key)
    # Recalculate date bindings after config changes even when working offline.
    if activity["display"] != display(activity):
        activity["display"] = display(activity)
        save(
            stage / DATA / "activity.json",
            (json.dumps(activity, indent=1) + "\n").encode(),
        )
    events = stage / "github-events.json"
    if events.exists():
        data = json.loads(events.read_bytes())
        gh["requests"] = len(data)
        gh["failed_requests"] = [e["status"] for e in data if e["status"] != 200]
        gh["retries"] = sum(e["attempt"] > 1 for e in data)
        gh["recovered"] |= any(e["attempt"] > 1 and e["status"] == 200 for e in data)
    cfg = json.loads((stage / "profile/hackerrank.json").read_bytes())
    adapters = {
        p.stem: reviewed(p) for p in sorted((stage / "profile/verified").glob("*.json"))
    }
    for name, spec in cfg.get("exports", {}).items():
        if name in adapters:
            raise IntegrityError("Duplicate provider name")
        adapters[name] = authorized_export(**spec)
    cfg["sources"] = sorted(set(cfg.get("sources", [])) | set(adapters))
    hr = collect(
        cfg, read("hackerrank.json"), monitor, offline=offline, adapters=adapters
    )
    write(stage / DATA / "hackerrank.json", hr)
    state = json.loads((ROOT / STATE).read_bytes()) if (ROOT / STATE).exists() else {}
    sources = fingerprint(stage)

    def needed(name, inputs):
        key = digest([sources, inputs])
        prior = state.get(name)
        state[name] = key
        regenerate = force or prior != key
        monitor.report["regenerated" if regenerate else "cached"].append(name)
        return regenerate

    dirty = force or any(
        not (ROOT / path).is_file() or hash_file(ROOT / path) != h
        for path, h in state.get("outputs", {}).items()
    )
    force = dirty
    if needed(
        "shield",
        [
            activity["lastYear"]["totalContributions"],
            activity["lifetimeCommits"],
            activity["accountCreatedAt"],
            next(row["rank"] for row in hr["results"] if row["edition"] == "2026-06"),
            activity["display"]["subtitle"],
            lang["top"],
        ],
    ):
        print("Rendering shieldcn")
        shield = SCRIPTS / "shieldcn"
        shutil.copytree(ROOT / shield / "node_modules", stage / shield / "node_modules")
        for script in ["build.mjs", "render.mjs"]:
            run("node", script, cwd=stage / shield)
        python("outline_shieldcn.py")
    if needed("model", activity["lastYear"]["weeks"]):
        print("Rendering skyline")
        python("build_models.py")
    if not dirty and state.get("sourceHash") == sources:
        # Only the calendar, heatmap and dated brands consume snapshot data.
        reuse = True
    else:
        reuse = False
    state["sourceHash"] = sources
    if needed("profile", [activity, lang, hr]):
        print("Rendering profile")
        run(
            sys.executable,
            str(SCRIPTS / "build_profile.py"),
            *(["--reuse-static"] if reuse else [])
        )
    else:
        shutil.copyfile(ROOT / "README.md", stage / "README.md")
    validate(stage)
    files = [Path("README.md")]
    for folder in ("assets/profile", "assets/readme-ui"):
        files.extend(
            p.relative_to(stage)
            for p in (stage / folder).rglob("*")
            if p.is_file()
            and p != stage / STATE
            and p.suffix in {".json", ".svg", ".stl"}
        )
    refs = set(
        re.findall(
            r'(?:srcset|src)="(assets/[^"]+)"', (stage / "README.md").read_text("utf8")
        )
    )
    state["outputs"] = {
        p.as_posix(): hash_file(stage / p)
        for p in files
        if p.as_posix() in refs or p.suffix in {".md", ".stl", ".json"}
    }
    save(stage / STATE, (json.dumps(state, sort_keys=True, indent=2) + "\n").encode())
    return files + [STATE]


def _refresh(monitor, offline=False, force=False, check=False):
    with TemporaryDirectory() as tmp:
        stage = Path(tmp)
        files = pipeline(stage, offline, force, monitor)
        monitor.report["validation"] = "passed"
        changed = [
            p
            for p in files
            if not (ROOT / p).exists() or hash_file(ROOT / p) != hash_file(stage / p)
        ]
        if not check:
            previous = {}
            try:
                for p in changed:
                    dest = ROOT / p
                    previous[dest] = dest.read_bytes() if dest.exists() else None
                    save(dest, (stage / p).read_bytes())
            except BaseException:
                for dest, old in previous.items():
                    if old is None:
                        dest.unlink(missing_ok=True)
                    else:
                        save(dest, old)
                raise
        print("Verified outputs. Changed files:", len(changed))
        monitor.report["changed"] = sorted(p.as_posix() for p in changed)
        monitor.report["checks"] = [
            "profile references",
            "SVG structure",
            "Markdown byte budget",
            "STL geometry",
            "identity and evidence records",
        ]
        monitor.report["history"] = {
            "verified_editions": len(
                json.loads((stage / DATA / "hackerrank.json").read_bytes())["results"]
            )
        }

        return changed


def refresh(offline=False, force=False, check=False):
    path = ROOT / ".refresh"
    with exclusive(path / "run.lock"):
        monitor = Monitor(path / "providers.json")
        try:
            files = _refresh(monitor, offline, force, check)
            monitor.report["status"] = (
                "degraded"
                if any(
                    v["availability"] in (INVALID, DOWN)
                    for v in monitor.report["providers"].values()
                )
                else "success"
            )
            if not offline and not check:
                write(monitor.cache, monitor.state)
            return files
        except BaseException as exc:
            monitor.report.update(
                status="failed",
                validation="failed or incomplete",
                failure=type(exc).__name__,
            )
            raise
        finally:
            from readme_ui.reliability import now

            monitor.report["ended"] = now().isoformat()
            write(
                path / ("check.json" if offline or check else "health.json"),
                monitor.report,
            )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for flag in ("offline", "force", "check"):
        parser.add_argument("--" + flag, action="store_true")
    refresh(**vars(parser.parse_args()))
