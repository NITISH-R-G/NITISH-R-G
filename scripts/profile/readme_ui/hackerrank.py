"""Read only the public contest directory and explicitly authorized result exports.
The JSON format here belongs to readme-ui, not to HackerRank.
"""

from __future__ import annotations
from urllib.request import Request, HTTPRedirectHandler, build_opener
from html.parser import HTMLParser
from datetime import date
from copy import deepcopy
import json, re
from pathlib import Path
from .reliability import IntegrityError

DIRECTORY = "https://www.hackerrank.com/contests"


class Direct(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def directory(timeout=12):
    req = Request(
        DIRECTORY,
        headers={"User-Agent": "readme-ui/1.0 public contest directory reader"},
    )
    with build_opener(Direct).open(req, timeout=timeout) as response:
        if response.status != 200 or response.headers.get_content_type() != "text/html":
            raise ValueError()
        data = response.read(4000001)
        if len(data) > 4000000:
            raise ValueError()
        return discover(data.decode())


class Listing(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = set()

    def handle_data(self, data):
        import calendar

        for i in range(1, 13):
            match = re.search(
                r"Orchestrate\s+" + calendar.month_name[i] + r"[’' ]+(?:20)?(\d\d)\b",
                data,
                re.I,
            )
            if match:
                self.links.add(f"20{match[1]}-{i:02}")

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        url = dict(attrs).get("href") or ""
        m = re.fullmatch(
            r"(?:https://www\.hackerrank\.com)?/contests/(hackerrank-orchestrate-[a-z0-9-]{2,64})(?:[/?#].*)?",
            url,
        )
        if m:
            self.handle_data(
                m[1].replace("hackerrank-orchestrate-", "Orchestrate ")[:-2]
                + " "
                + m[1][-2:]
            )


def discover(html):
    listing = Listing()
    listing.feed(html)
    if not listing.links:
        raise ValueError("Unrecognized contest listing")
    return sorted(listing.links)


def require(value):
    if not value:
        raise ValueError("Invalid result record")


def label(value):
    require(
        isinstance(value, str)
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .+()#-]{0,55}", value)
    )
    return value


def merge(history, feed, username):
    """Only call on reviewed records or authenticated, authoritative adapter output."""
    if not re.fullmatch(r"[a-zA-Z0-9_]{2,64}", username):
        raise IntegrityError("Bad username")
    require(feed["version"] == 1 and feed["username"] == username)
    out = deepcopy(
        history
        or dict(
            version=1,
            username=username,
            results=[],
            certificates=[],
            badges=[],
            statistics={},
        )
    )
    if out["username"] != username:
        raise IntegrityError("Mismatched local identity")
    require(set(feed) <= set(out))
    pending = set()
    accepted = 0
    for group, key, fields in [
        (
            "results",
            "edition",
            {
                "edition",
                "rank",
                "status",
                "url",
                "entries",
                "band",
                "score",
                "medal",
                "username",
            },
        ),
        ("certificates", "id", {"id", "name", "url", "username", "status"}),
        ("badges", "name", {"name", "stars", "medal", "url", "username", "status"}),
    ]:
        index = {x[key]: x for x in out[group]}
        rows = feed.get(group, [])
        require(isinstance(rows, list))
        for row in rows:
            require(
                isinstance(row, dict)
                and set(row) <= fields
                and row["username"] == username
            )
            ident = row[key]
            if group == "results":
                require(re.fullmatch(r"20\d\d-\d\d", ident))
                date.fromisoformat(ident + "-01")
            if row["status"] == "provisional":
                if group == "results":
                    pending.add(ident)
                continue
            require(row["status"] == "final")
            url = row["url"]
            profile = "https://www.hackerrank.com/profile/" + username
            if group == "results":
                require(
                    url == profile
                    or re.fullmatch(
                        r"https://www\.hackerrank\.com/contests/[a-z0-9-]+(?:/challenges/[a-z0-9-]+)?/leaderboard",
                        url,
                    )
                )
                require(type(row["rank"]) is int and row["rank"] > 0)
                if "entries" in row:
                    require(
                        type(row["entries"]) is int and row["entries"] >= row["rank"]
                    )
                if "score" in row:
                    require(
                        type(row["score"]) in (int, float) and 0 <= row["score"] <= 100
                    )
                if "band" in row:
                    require(re.fullmatch(r"Top (?:100|[1-9]\d?)%", row["band"]))
            elif group == "certificates":
                require(
                    re.fullmatch("[0-9a-f]{12,32}", ident)
                    and url == "https://www.hackerrank.com/certificates/" + ident
                )
                label(row["name"])
            else:
                label(ident)
                require(
                    url == profile
                    and type(row["stars"]) is int
                    and 1 <= row["stars"] <= 10
                )
            if "medal" in row:
                require(row["medal"] in ("Gold", "Silver", "Bronze"))
            old = index.get(ident, {})
            if group == "badges" and old and row["stars"] > old["stars"]:
                old = {k: v for k, v in old.items() if k not in ("stars", "medal")}
            if any(old[k] != row[k] for k in old.keys() & row.keys()):
                raise ValueError("Conflicting final records")
            index[ident] = {**old, **row}
            accepted += 1
        out[group] = [index[k] for k in sorted(index)]
    require(isinstance(feed.get("statistics", {}), dict))
    for k, v in feed.get("statistics", {}).items():
        require(
            k in {"solved", "challenges", "points"}
            and type(v) is int
            and v > 0
            and v >= out["statistics"].get(k, 0)
        )
        out["statistics"][k] = v
        accepted += 1
    require(accepted or pending)
    return out, sorted(pending)


def checked(data, username):
    try:
        result, pending = merge(None, data, username)
        require(not pending and result == data)
        return result
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise IntegrityError("Invalid saved HackerRank history") from exc


def collect(config, old, monitor, *, offline=False, adapters=None):
    user = config["username"]
    current = checked(old, user)
    cached = sorted(
        set(config.get("knownEditions", []))
        | set(monitor.state.get("hackerrank.directory", {}).get("editions", []))
        | {r["edition"] for r in current["results"]}
    )
    directory_ids = monitor.call(
        "hackerrank.directory",
        lambda: directory(config.get("timeout", 12)),
        fallback=cached,
        offline=offline,
    )
    directory_ids = sorted(set(cached) | set(directory_ids or []))
    monitor.state["hackerrank.directory"]["editions"] = directory_ids
    monitor.report["editions"] = directory_ids
    monitor.report["unmatched_editions"] = sorted(
        set(directory_ids) - {r["edition"] for r in current["results"]}
    )
    sources = config.get("sources", [])
    conflicts = set()
    if not sources:
        monitor.call(
            "hackerrank.results",
            None,
            fallback=current,
            previous=config.get("verifiedAt"),
        )
    for name in sources:
        if not re.fullmatch("[A-Za-z0-9_-]+", name) or name not in (adapters or {}):
            raise IntegrityError("Unregistered trusted source")

        def fetch():
            data = adapters[name](user, directory_ids or [], config.get("timeout", 12))
            try:
                updated, pending = merge(current, data, user)
            except ValueError as error:
                if str(error) == "Conflicting final records":
                    conflicts.add(name)
                raise
            if any(
                r["edition"] > monitor.clock().strftime("%Y-%m")
                for r in updated["results"]
                if r not in old["results"]
            ):
                raise ValueError("Future result")
            monitor.report.setdefault("provisional", {})[name] = pending
            return updated

        current = monitor.call(
            "hackerrank." + name,
            fetch,
            offline=offline,
            fallback=current,
            hours=config.get("hours", 0),
            attempts=config.get("attempts", 3),
        )
    if conflicts:
        monitor.report["conflicts"] = sorted(conflicts)
        return old
    monitor.report["unmatched_editions"] = sorted(
        set(directory_ids) - {r["edition"] for r in current["results"]}
    )
    return current


def reviewed(path):
    """Register only operator-reviewed files, never arbitrary URLs from discovery."""

    def read(user, editions, timeout):
        try:
            return json.loads(Path(path).read_bytes())
        except FileNotFoundError as exc:
            raise ValueError("Missing export") from exc

    return read


def authorized_export(url, *, approved_host, token_variable=None, normalize=json.loads):
    """An explicitly provisioned, trusted HTTPS export, never a guessed community endpoint."""
    import os
    from urllib.parse import urlsplit
    from .refresh import Unavailable

    if token_variable and not re.fullmatch("HR_EXPORT_[A-Z0-9_]+", token_variable):
        raise IntegrityError("Use a dedicated HR_EXPORT_ secret")
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname != approved_host
        or not approved_host
        or parsed.username is not None
        or parsed.port not in (None, 443)
        or parsed.query
        or parsed.fragment
        or approved_host.endswith("hackerrank.com")
        or not re.fullmatch(r"[a-z0-9.-]+", approved_host)
        or any(ord(char) <= 32 or char == chr(92) for char in url)
    ):
        raise IntegrityError("Expected a trusted external export host")

    def fetch(user, editions, timeout):
        headers = {"Accept": "application/json"}
        if token_variable:
            token = os.environ.get(token_variable)
            if not token:
                raise Unavailable("Missing export credential")
            headers["Authorization"] = "Bearer " + token
        with build_opener(Direct).open(
            Request(url, headers=headers), timeout=timeout
        ) as response:
            require(
                response.status == 200
                and response.headers.get_content_type() == "application/json"
            )
            data = response.read(2000001)
            require(len(data) <= 2000000)
            return normalize(data)

    return fetch
