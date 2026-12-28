"""Fetch real GitHub activity for the profile: the last-year contribution calendar and the
lifetime commit curve (monthly windows, the same method as shieldcn's commit-history provider).

Requires an authenticated `gh` CLI (or GH_TOKEN). Writes assets/profile/data/activity.json,
which the offline build reads. Run with --check to validate the query without writing.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
OUT = REPO / "assets" / "profile" / "data" / "activity.json"


CALENDAR_QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt id followers { totalCount } following { totalCount }
    contributionsCollection {
      totalCommitContributions
      hasAnyRestrictedContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
    }
  }
}
"""


from readme_ui.refresh import (
    github as request,
    Unavailable,
    calendar_metrics,
    period,
    save,
    digest,
)
import re

LANGUAGES_OUT = OUT.with_name("languages.json")
CONFIG = json.loads((REPO / "profile/refresh.json").read_bytes())
LOGIN = CONFIG["login"]
if not re.fullmatch("[A-Za-z0-9-]{1,39}", LOGIN):
    raise ValueError("Invalid login")


EVENTS = []


def github(endpoint, **kwargs):
    return request(endpoint, events=EVENTS, **kwargs)


def graphql(query, **variables):
    return github("graphql", query=query, fields=variables)


def count(n):
    if type(n) is not int or n < 0:
        raise ValueError("Missing or invalid count")
    return n


def month_windows(created: dt.datetime, now: dt.datetime):
    """[from, to) windows, one per calendar month, ending at `now`."""
    windows = []
    cursor = dt.datetime(created.year, created.month, 1, tzinfo=dt.timezone.utc)
    while cursor < now:
        nxt_year, nxt_month = (
            (cursor.year + 1, 1)
            if cursor.month == 12
            else (cursor.year, cursor.month + 1)
        )
        nxt = dt.datetime(nxt_year, nxt_month, 1, tzinfo=dt.timezone.utc)
        windows.append((cursor, min(nxt, now)))
        cursor = nxt
    return windows


def commit_history(created: dt.datetime, now: dt.datetime):
    windows = month_windows(created, now)
    counts = []
    for start in range(0, len(windows), 12):
        batch = windows[start : start + 12]
        fields = "\n".join(
            f'w{start + i}: contributionsCollection(from: "{a.isoformat()}", to: "{(b-dt.timedelta(seconds=1)).isoformat()}") '
            "{ totalCommitContributions }"
            for i, (a, b) in enumerate(batch)
        )
        query = f"query($login: String!) {{ user(login: $login) {{ {fields} }} }}"
        user = graphql(query, login=LOGIN)["user"]
        for i in range(len(batch)):
            counts.append(count(user[f"w{start + i}"]["totalCommitContributions"]))
    points = [{"date": created.isoformat(), "value": 0}]
    running = 0
    for (_, end), value in zip(windows, counts):
        running += value
        points.append({"date": end.isoformat(), "value": running})
    return {"total": running, "points": points}


REPOS = """
query($login:String!, $after:String, $id:ID!, $since:GitTimestamp!) {
 user(login:$login) {
  repositories(first:20,after:$after,privacy:PUBLIC,ownerAffiliations:[OWNER],orderBy:{field:NAME,direction:ASC}) {
   totalCount pageInfo { hasNextPage endCursor }
   nodes {
    name isPrivate isFork isArchived createdAt pushedAt stargazerCount forkCount
    licenseInfo { spdxId }
    issues(states:OPEN) { totalCount }
    releases(first:30,orderBy:{field:CREATED_AT,direction:DESC}) {
      totalCount pageInfo { hasNextPage endCursor } nodes { publishedAt isDraft tagName }
    }
    languages(first:100) { totalSize edges { size node { name } } }
    defaultBranchRef { target { ... on Commit { allTime:history(author:{id:$id}) { totalCount } history(since:$since,author:{id:$id}) { totalCount } } } }
   }
  }
 }
}
"""


def repositories(uid, today):
    cursor = None
    repos = {}
    totals = {}
    since = (today - dt.timedelta(days=29)).isoformat() + "T00:00:00Z"
    while True:
        page = graphql(
            REPOS,
            login=LOGIN,
            id=uid,
            since=since,
            **({"after": cursor} if cursor else {}),
        )["user"]["repositories"]
        for row in page["nodes"]:
            name = row["name"]
            if (
                row["isPrivate"] is not False
                or name in repos
                or not re.fullmatch(r"[\w.-]+", name)
            ):
                raise ValueError("Invalid public repository")
            own = name.lower() == LOGIN.lower()
            langs = row["languages"]
            if sum(count(e["size"]) for e in langs["edges"]) != count(
                langs["totalSize"]
            ):
                raise ValueError("Incomplete languages")
            if not row["isFork"]:
                for edge in langs["edges"]:
                    lang = edge["node"]["name"]
                    totals[lang] = totals.get(lang, 0) + edge["size"]
            rel = row["releases"]
            items = list(rel["nodes"])
            cursor_info = rel["pageInfo"]
            while cursor_info["hasNextPage"]:
                more = graphql(
                    """query($login:String!, $repo:String!, $cursor:String!) {
                    repository(owner:$login,name:$repo) {
                      isPrivate releases(first:100,after:$cursor,orderBy:{field:CREATED_AT,direction:DESC}) {
                        nodes { publishedAt isDraft tagName } pageInfo { hasNextPage endCursor }
                      }
                    }
                }""",
                    login=LOGIN,
                    repo=name,
                    cursor=cursor_info["endCursor"],
                )["repository"]
                if more["isPrivate"] is not False or not more["releases"]["nodes"]:
                    raise ValueError("Unexpected release page")
                items.extend(more["releases"]["nodes"])
                cursor_info = more["releases"]["pageInfo"]
            if count(rel["totalCount"]) != len(items):
                raise ValueError("Incomplete releases")
            published = [v for v in items if v["isDraft"] is False and v["publishedAt"]]
            latest = max(published, key=lambda v: v["publishedAt"], default=None)
            branch = row["defaultBranchRef"]
            repos[name] = dict(
                stars=count(row["stargazerCount"]),
                forks=count(row["forkCount"]),
                fork=row["isFork"],
                archived=row["isArchived"],
                issues=count(row["issues"]["totalCount"]),
                license=(row["licenseInfo"] or {}).get("spdxId"),
                created=row["createdAt"][:10],
                pushed=row["pushedAt"][:10] if row["pushedAt"] and not own else None,
                publicCommits=(
                    count(branch["target"]["allTime"]["totalCount"]) if branch else None
                ),
                commits30=(
                    count(branch["target"]["history"]["totalCount"])
                    if branch and not own
                    else None
                ),
                releases=len(published),
                latest=latest["tagName"] if latest else None,
                released=latest["publishedAt"][:10] if latest else None,
            )
        if not page["pageInfo"]["hasNextPage"]:
            break
        nxt = page["pageInfo"]["endCursor"]
        if not nxt or nxt == cursor:
            raise ValueError("Invalid page")
        cursor = nxt
    if len(repos) != count(page["totalCount"]) or not totals:
        raise ValueError("Incomplete repository data")
    size = sum(totals.values())
    ranked = sorted(totals.items(), key=lambda pair: (-pair[1], pair[0]))[:6]
    languages = dict(
        scope="public, non-fork repositories owned by the account",
        repositories=sum(not r["fork"] for r in repos.values()),
        totalBytes=size,
        top=[dict(name=k, bytes=v, share=round(100 * v / size)) for k, v in ranked],
    )
    return repos, languages


def public_stats(data, repos):
    terms = dict(
        pr="is:pr",
        merged="is:pr is:merged",
        opened="is:pr is:open",
        issues="is:issue",
        closed="is:issue is:closed",
        external=f"is:pr is:merged -user:{LOGIN}",
    )
    fields = " ".join(
        f'{k}:search(type:ISSUE,query:"is:public author:{LOGIN} {term}",first:1){{issueCount}}'
        for k, term in terms.items()
    )
    results = graphql("query {" + fields + "}")
    stats = {k: count(results[k]["issueCount"]) for k in terms}
    for key in ["following", "followers"]:
        stats[key] = count(data[key]["totalCount"])
    for key in ["forks", "stars", "releases"]:
        stats[key] = sum(item[key] for item in repos.values())
    stats["public"] = len(repos)
    stats["ownedCommits"] = sum(
        row["publicCommits"] or 0 for row in repos.values() if not row["fork"]
    )
    stats["orgs"] = []
    page = 1
    while True:
        orgs = github(f"users/{LOGIN}/orgs?per_page=100&page={page}")
        stats["orgs"].extend(row["login"] for row in orgs)
        if len(orgs) < 100:
            break
        page += 1
    stats["orgs"].sort()
    return stats


def visible_restricted(collection):
    # A hidden count and a true zero are indistinguishable to a repository token.
    value = collection.get("restrictedContributionsCount")
    if value is None or not collection.get("hasAnyRestrictedContributions"):
        return None
    if not count(value):
        raise ValueError("Inconsistent restricted aggregate")
    return value


def snapshot(now):
    data = graphql(CALENDAR_QUERY, login=LOGIN)["user"]
    collection = data["contributionsCollection"]
    calendar = collection["contributionCalendar"]
    created = dt.datetime.fromisoformat(data["createdAt"].replace("Z", "+00:00"))
    days = [d for w in calendar["weeks"] for d in w["contributionDays"]]
    y = calendar_metrics(days)
    if len(days) not in (365, 366, 367) or y["totalContributions"] != count(
        calendar["totalContributions"]
    ):
        raise ValueError("Incomplete calendar")
    y.update(firstDay=days[0]["date"], lastDay=days[-1]["date"])
    today = dt.date.fromisoformat(y["lastDay"])
    if abs((today - now.date()).days) > 1:
        raise ValueError("Stale response")
    y["restrictedContributions"] = visible_restricted(collection)
    history = commit_history(created, now)
    repos, langs = repositories(data["id"], today)
    stats = public_stats(data, repos)
    result = dict(
        login=LOGIN,
        accountCreatedAt=created.date().isoformat(),
        lastYear=y,
        lifetimeCommits=history,
        repositories=repos,
        stats=stats,
    )
    return result, langs


def signature(activity, langs):
    a = json.loads(json.dumps(activity))
    a.pop("fetchedAt", None)
    a.pop("display", None)
    a["lifetimeCommits"]["points"][-1]["date"] = a["lastYear"]["lastDay"]
    return digest([a, {k: v for k, v in langs.items() if k != "fetchedAt"}])


def display(a):
    y = a["lastYear"]
    stats = a["stats"]
    repos = a["repositories"]
    result = {}
    today = dt.date.fromisoformat(y["lastDay"])

    def month(value, fmt="%b %Y"):
        return dt.date.fromisoformat(value + "-01").strftime(fmt)

    result["accountMonth"] = month(a["accountCreatedAt"][:7], "%B %Y")
    result["iitPeriod"] = month(CONFIG["iitStart"]) + " – " + CONFIG["iitEndYear"]
    for key, (start, end) in CONFIG["periods"].items():
        result[key + "Period"] = (
            month(start) + " – " + (month(end) if end else "present")
        )
        result[key + "Start"] = month(start, "%B %Y")
        state, months = period(start, end, today)
        result[key] = f"{state} · {months} mo" if months else state
    active = result["auric"].startswith("Current")
    result["subtitle"] = (
        "Computer Vision Intern at Auric AI Labs"
        if active
        else "Computer vision and AI agents"
    )
    result["iit"] = f"{period(CONFIG['iitStart'],None,today)[1]} months since enrolment"
    result["intro"] = (
        "I research computer vision at Auric AI Labs"
        if active
        else "I work on computer vision"
    )
    result["updated"] = a["fetchedAt"][:16].replace("T", " ") + " UTC"
    r = y["restrictedContributions"]
    result["restricted"] = (
        f"{r:,} restricted contributions reported by GitHub."
        if r is not None
        else "Restricted contribution count unavailable."
    )
    result["streak"] = (
        f"Streak at capture · {y['current']} days   /   Longest in this window · {y['longest']} days"
    )
    result["totals"] = (
        f"{stats['public']} public repositories · {stats['stars']} stars · {stats['forks']} forks · {stats['releases']} releases · {stats['followers']} followers · {stats['following']} following"
    )
    result["work"] = (
        f"Public pull requests · {stats['pr']} authored, {stats['merged']} merged, {stats['opened']} open. {stats['external']} merged outside my account. Public issues · {stats['issues']} authored, {stats['closed']} closed."
    )
    result["today"] = (
        f"{list(y['daily'].values())[-1]} on {today.isoformat()} · {y['weekly'][-1]} this week · {list(y['monthly'].values())[-1]} this month · {a['lifetimeCommits']['total']:,} lifetime commit contributions · {stats['ownedCommits']:,} commits by me on default branches of public originals"
    )
    for field in ("commits30", "created", "pushed"):
        top = sorted(
            (
                name
                for name, v in repos.items()
                if v[field] and not v["fork"] and name.lower() != LOGIN.lower()
            ),
            key=lambda name: repos[name][field],
            reverse=True,
        )[:3]
        result[field] = (
            " · ".join(name + (" (" + str(repos[name][field]) + ")") for name in top)
            or "No matching repositories"
        )
    result["orgs"] = ", ".join(stats["orgs"]) or "None listed"
    for i, name in enumerate(CONFIG["projects"]):
        repo = next(
            (v for k, v in repos.items() if k.casefold() == name.casefold()), None
        )
        line = "Not listed publicly"
        if repo:
            state = "Archived" if repo["archived"] else "Public"
            line = f"{state} · Last push {repo['pushed'] or 'unavailable'} · {repo['issues']} open issues"
            if repo["license"] and repo["license"] != "NOASSERTION":
                line += " · " + repo["license"]
            if repo["released"]:
                line += " · Release " + repo["released"]
        result["project" + str(i)] = name + " · " + line
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    a, l = snapshot(now)
    if OUT.exists() and LANGUAGES_OUT.exists():
        old, previous = json.loads(OUT.read_bytes()), json.loads(
            LANGUAGES_OUT.read_bytes()
        )
        if signature(a, l) == signature(old, previous):
            a, l = old, previous
    a.setdefault("fetchedAt", now.isoformat())
    l["fetchedAt"] = a["fetchedAt"]
    a["display"] = display(a)
    if not args.check:
        for path, value in [(OUT, a), (LANGUAGES_OUT, l)]:
            save(path, (json.dumps(value, indent=1) + "\n").encode())
    print(
        "Validated GitHub snapshot",
        a["fetchedAt"],
        a["lastYear"]["totalContributions"],
        "contributions",
    )


if __name__ == "__main__":
    try:
        main()
    except Unavailable:
        sys.exit(75)
    except (ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
        if str(exc) in ("Invalid public repository", "Unexpected release page"):
            sys.exit(77)
        sys.exit(65)
    except Exception:
        sys.exit("Internal collector error. API response suppressed.")
    finally:
        if __import__("os").environ.get("PROFILE_DIAGNOSTICS"):
            (REPO / "github-events.json").write_text(json.dumps(EVENTS))
