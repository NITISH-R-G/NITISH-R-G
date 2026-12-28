"""Optional refresh utilities. Importing this module never accesses the network."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import random


def digest(value):
    return sha256(
        json.dumps(value, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()


def save(path, data):
    """Replace one output atomically, keeping the mtime of unchanged files."""
    path = Path(path)
    if path.exists() and path.read_bytes() == data:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        f.write(data)
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return True


class Unavailable(RuntimeError):
    """No usable response. Never include raw provider output in this exception."""


def github(
    endpoint,
    *,
    query=None,
    fields=None,
    sleep=time.sleep,
    run=subprocess.run,
    timeout=65,
    jitter=random.random,
    events=None,
):
    """GET public resources or run a read-only GraphQL query using gh auth."""
    if (
        not re.fullmatch(r"[a-zA-Z0-9_./?&%+=:-]+", endpoint)
        or endpoint.startswith(("-", "/", "http:", "https:"))
        or ".." in endpoint
    ):
        raise ValueError("Invalid API path")
    cmd = ["gh", "api", "--hostname", "github.com", "--include", endpoint]
    if query is not None:
        if endpoint != "graphql" or not query.lstrip().startswith("query"):
            raise ValueError("Expected a query")
        cmd += ["-f", "query=" + query]
        for key, value in (fields or {}).items():
            cmd += ["-f", f"{key}={value}"]
    for attempt in range(4):
        wait = 2 ** (attempt + 1)
        status = 0
        if events is not None:
            events.append({"attempt": attempt + 1, "status": "timeout"})
        try:
            proc = run(
                cmd,
                capture_output=True,
                encoding="utf8",
                errors="replace",
                timeout=timeout,
            )
            headers, _, body = proc.stdout.replace("\r\n", "\n").partition("\n\n")
            meta = {
                k.lower(): v.strip()
                for k, _, v in (
                    line.partition(":") for line in headers.splitlines()[1:]
                )
            }
            status = int(headers.split()[1]) if headers.startswith("HTTP/") else 0
            if events is not None:
                events[-1]["status"] = (
                    status
                    if not proc.returncode
                    else ("error" if status == 200 else status)
                )
            if status == 200 and not proc.returncode:
                result = json.loads(body)
                if query is None:
                    return result
                if not result.get("errors") and result.get("data"):
                    return result["data"]
                if events is not None:
                    events[-1]["status"] = "partial"
            elif status in (400, 401, 404, 422) or (
                status == 403
                and not "retry-after" in meta
                and meta.get("x-ratelimit-remaining") != "0"
            ):
                break
            if "retry-after" in meta:
                wait = max(wait, int(meta["retry-after"]))
            elif meta.get("x-ratelimit-remaining") == "0":
                wait = max(
                    wait, int(meta.get("x-ratelimit-reset", 0)) - int(time.time()) + 1
                )
            elif status in (403, 429) or (status == 200 and proc.returncode):
                wait = 60 * (2**attempt)
        except (ValueError, subprocess.TimeoutExpired):
            pass
        if attempt == 3 or wait > 180:
            break
        sleep(wait + jitter())
    raise Unavailable(
        "GitHub request failed or quota exhausted. Retaining previous snapshot."
    )


@dataclass(frozen=True)
class Provider:
    fetch: object
    validate: object
    hours: float = 24
    fallback: bool = False

    def read(self, path, now, *, offline=False, force=False):
        """Cache outside committed output. Return (value, stale). Fail closed by default."""
        path = Path(path)
        if self.hours < 0:
            raise ValueError("Negative interval")
        old = json.loads(path.read_bytes()) if path.exists() else None
        if old and not self.validate(old["value"]):
            raise ValueError("Invalid cache")
        due = not old or now >= datetime.fromisoformat(old["at"]) + timedelta(
            hours=self.hours
        )
        if offline or (not force and not due):
            if not old:
                raise Unavailable("No offline data")
            return old["value"], due
        try:
            value = self.fetch()
            if not self.validate(value):
                raise Unavailable("Invalid provider response")
        except (Unavailable, OSError):
            if old and self.fallback:
                return old["value"], True
            raise
        save(
            path,
            json.dumps(dict(at=now.isoformat(), value=value), allow_nan=False).encode(),
        )
        return value, False


def period(start, end, today):
    """Inclusive month precision, with an optional configured final month."""
    first = date.fromisoformat(start + "-01")
    last = date.fromisoformat(end + "-01") if end else None
    current = today.replace(day=1)
    if last and last < first:
        raise ValueError("Invalid period")
    through = min(current, last or current)
    months = max(0, (through.year - first.year) * 12 + through.month - first.month + 1)
    status = (
        "Upcoming"
        if current < first
        else "Completed" if last and current > last else "Current"
    )
    return status, months


def calendar_metrics(days):
    """Validate consecutive dates and compute streaks within the supplied window."""
    monthly, daily, weeks = {}, {}, []
    previous = None
    best = streak = total = 0
    for day in days:
        d = date.fromisoformat(day["date"])
        n = day["contributionCount"]
        slot = (d.weekday() + 1) % 7
        if (
            type(n) is not int
            or n < 0
            or slot != day["weekday"]
            or (previous and d - previous != timedelta(days=1))
        ):
            raise ValueError("Invalid calendar")
        if not weeks or not slot:
            weeks.append([0] * 7)
        weeks[-1][slot] = n
        daily[d.isoformat()] = n
        month = d.isoformat()[:7]
        monthly[month] = monthly.get(month, 0) + n
        total += n
        streak = streak + 1 if n else 0
        best = max(best, streak)
        previous = d
    if not weeks:
        raise ValueError("Empty calendar")
    return dict(
        weeks=weeks,
        daily=daily,
        monthly=monthly,
        weekly=list(map(sum, weeks)),
        totalContributions=total,
        current=streak,
        longest=best,
    )


def incremental(path, dependencies, render):
    """Fingerprint inputs and output. Include renderer version in dependencies."""
    path = Path(path)
    state = path.with_suffix(path.suffix + ".inputs")
    key = digest(dependencies)
    if (
        path.exists()
        and state.exists()
        and state.read_text() == key + sha256(path.read_bytes()).hexdigest()
    ):
        return False
    data = render()
    changed = save(path, data)
    save(state, (key + sha256(data).hexdigest()).encode())
    return changed


def workflow(
    *,
    minute=17,
    hour=5,
    interval=24,
    script="scripts/refresh.py",
    outputs=("README.md", "assets"),
    packages=("fonttools", "uharfbuzz"),
    node_dir=None,
    lock=None,
    export_secret=None,
    inputs=("scripts", "profile", "fonts", "assets/evidence", ".github/workflows"),
):
    """Generate a refresh workflow for the default branch."""
    if not (
        type(minute) is int
        and 0 <= minute < 60
        and type(hour) is int
        and 0 <= hour < 24
        and type(interval) is int
        and interval > 0
        and 24 % interval == 0
    ):
        raise ValueError("Invalid schedule")

    def path(s):
        if (
            not re.fullmatch(r"[a-zA-Z0-9_.][a-zA-Z0-9_./-]*", s)
            or s == "."
            or ".." in s
        ):
            raise ValueError("Invalid path")
        return s

    if not outputs or any(
        not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", s) for s in packages
    ):
        raise ValueError("Invalid workflow configuration")
    if export_secret and not re.fullmatch("HR_EXPORT_[A-Z0-9_]+", export_secret):
        raise ValueError("Invalid secret name")
    secret_line = (
        ("          " + export_secret + ": ${{ secrets." + export_secret + " }}\n")
        if export_secret
        else ""
    )
    hours = ",".join(str(i) for i in range(24) if (i - hour) % interval == 0)
    setup = ""
    if node_dir:
        setup = """      - uses: actions/setup-node@8fccf151e3ba8038c300f83b40c8fd1e94f9c5ce # v7.2.0
        with:
          node-version: "22.24.0"
          package-manager-cache: false
"""
    setup += """      - name: Install dependencies
        run: |
          retry() {
            for delay in 2 6 18; do
              if "$@"; then return 0; fi
              sleep "$((delay + RANDOM % 3))"
            done
            return 1
          }
"""
    if lock:
        setup += (
            "          retry python -m pip install --only-binary=:all: --require-hashes -r "
            + path(lock)
            + "\n"
        )
    elif packages:
        setup += "          retry python -m pip install " + " ".join(packages) + "\n"
    if node_dir:
        setup += (
            "          retry npm --prefix "
            + path(node_dir)
            + " ci --ignore-scripts --no-fund --no-audit\n"
        )
    template = """# Generated with readme_ui.refresh.workflow
name: profile-assets
on:
  schedule:
    - cron: "@CRON@"
  workflow_dispatch:
    inputs:
      report_only:
        description: "Check hosted data and rendering without writing to the branch"
        type: boolean
        default: true

permissions: {}
env:
  GH_PROMPT_DISABLED: "1"
  GIT_TERMINAL_PROMPT: "0"
  PIP_NO_INPUT: "1"
concurrency:
  group: profile-assets
  cancel-in-progress: false

jobs:
  build:
    if: github.ref == format('refs/heads/{0}', github.event.repository.default_branch)
    runs-on: ubuntu-24.04
    timeout-minutes: 25
    permissions:
      contents: read
    outputs:
      changed: ${{ steps.diff.outputs.changed }}
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          persist-credentials: false
      - uses: actions/setup-python@6d4fd22b20465ccc0f7354476588e8df7c9ca0e0 # v7.1.0
        with:
          python-version: "3.12.16"
      - uses: actions/cache@55cc8345863c7cc4c66a329aec7e433d2d1c52a9 # v6.1.0
        with:
          path: .refresh/providers.json
          key: profile-providers-v1-${{ github.run_id }}-${{ github.run_attempt }}
          restore-keys: profile-providers-v1-
@SETUP@      - name: Refresh and validate in staging
        env:
          GH_TOKEN: ${{ github.token }}
@SECRET@        run: python @SCRIPT@
      - name: Save provider report
        if: always()
        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        with:
          name: providers-${{ github.run_attempt }}
          path: .refresh/health.json
          include-hidden-files: true
          retention-days: 14
          if-no-files-found: warn
      - id: diff
        env:
          REPORT_ONLY: ${{ github.event_name == 'workflow_dispatch' && inputs.report_only }}
        run: |
          if [ "$REPORT_ONLY" = true ]; then
            echo "changed=false" >> "$GITHUB_OUTPUT"
            exit 0
          fi
          git add -- @OUTPUTS@
          if git diff --cached --quiet; then
            echo "changed=false" >> "$GITHUB_OUTPUT"
          else
            git diff --cached --binary --no-renames > "$RUNNER_TEMP/profile.patch"
            echo "changed=true" >> "$GITHUB_OUTPUT"
          fi
      - uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        if: steps.diff.outputs.changed == 'true'
        with:
          name: profile-patch-${{ github.run_id }}
          path: ${{ runner.temp }}/profile.patch
          overwrite: true
          retention-days: 1
          if-no-files-found: error
  update:
    needs: build
    if: needs.build.outputs.changed == 'true'
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    permissions:
      contents: write
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
      - uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2
        with:
          name: profile-patch-${{ github.run_id }}
          path: ${{ runner.temp }}
      - name: Apply generated files only
        run: |
          git apply --index "$RUNNER_TEMP/profile.patch"
          git diff --cached --quiet -- . @EXCLUDES@ || exit 1
          git diff --cached --check
          if git diff --cached --quiet; then exit 0; fi
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git commit -m "chore(profile): refresh generated assets"
          for attempt in 1 2 3; do
            if git fetch --no-tags origin "refs/heads/$GITHUB_REF_NAME"; then
              if git merge-base --is-ancestor HEAD FETCH_HEAD; then exit 0; fi
              git merge-base --is-ancestor "$GITHUB_SHA" FETCH_HEAD || exit 1
              if ! git diff --quiet "$GITHUB_SHA" FETCH_HEAD -- @INPUTS@ @OUTPUTS@; then
                echo "::error::Profile inputs or outputs changed on the remote. Skipping stale patch."
                exit 1
              fi
              git rebase FETCH_HEAD
              if git push origin "HEAD:refs/heads/$GITHUB_REF_NAME"; then exit 0; fi
            fi
            sleep "$((attempt * 4 + RANDOM % 4))"
          done
          exit 1
  health:
    if: always() && needs.build.result != 'skipped'
    needs: [build, update]
    runs-on: ubuntu-24.04
    timeout-minutes: 3
    permissions: {}
    steps:
      - uses: actions/download-artifact@9000827ccba6bdab643e8b6fd33ac0654aef8333 # v8.0.2
        with:
          pattern: providers-${{ github.run_attempt }}
          merge-multiple: true
          path: reports
      - name: Summarize workflow
        env:
          BUILD: ${{ needs.build.result }}
          UPDATE: ${{ needs.update.result }}
        run: |
          if [ ! -f reports/health.json ]; then echo '{}' > empty.json; file=empty.json; else file=reports/health.json; fi
          jq --arg build "$BUILD" --arg update "$UPDATE" '.workflow = {build:$build,update:$update}' "$file" > health.json
      - uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7.0.2
        with:
          name: refresh-health-${{ github.run_attempt }}
          path: health.json
          retention-days: 14
"""
    return (
        template.replace("@CRON@", f"{minute} {hours} * * *")
        .replace("@INPUTS@", " ".join(map(path, inputs)))
        .replace("@SECRET@", secret_line)
        .replace("@SCRIPT@", path(script))
        .replace("@SETUP@", setup)
        .replace("@OUTPUTS@", " ".join(map(path, outputs)))
        .replace("@EXCLUDES@", " ".join("':(exclude)" + path(o) + "'" for o in outputs))
    )


def sync_sources(specs, adapters, cache, output, now, *, offline=False):
    """Materialize declared named sources for profile.resolve, without running a renderer.

    Adapters are trusted (fetch, validate) pairs. Only projected, public fields belong here.
    Keep the cache outside version control. Invalid required data prevents publication.
    """
    values = {}
    stale = []
    for name, spec in specs.items():
        if not re.fullmatch("[A-Za-z0-9_-]+", name):
            raise ValueError("Bad source name")
        if "static" in spec:
            values[name] = spec["static"]
            continue
        fetch, validate = adapters[spec["adapter"]]
        provider = Provider(
            fetch,
            validate,
            hours=spec.get("hours", 24),
            fallback=spec.get("fallback", False),
        )
        key = name + "-" + digest(spec)[:16] + ".json"
        values[name], expired = provider.read(Path(cache) / key, now, offline=offline)
        if expired:
            stale.append(name)
    save(
        output,
        (json.dumps(values, allow_nan=False, indent=2, sort_keys=True) + "\n").encode(),
    )
    return stale
