"""Project layout bindings. This module performs no network access."""

import json
from pathlib import Path
from readme_ui.hackerrank import checked
from readme_ui.showcase import (
    AchievementTimeline,
    CompetitionHistory,
    ProfileStatistics,
    MedalCard,
    SkillBadge,
    CertificationCard,
)


def layout(root, assets=None):
    cfg = json.loads((root / "profile/hackerrank.json").read_bytes())
    data = checked(
        json.loads((root / "assets/profile/data/hackerrank.json").read_bytes()),
        cfg["username"],
    )
    history = CompetitionHistory(tuple(data["results"]))
    url = "https://www.hackerrank.com/profile/" + cfg["username"]
    brand = (assets or {}).get("si-hackerrank")
    certs = data["certificates"]
    cards = {}

    def image(key, card, alt, href=url, dual=False):
        cards[key] = (card, dual)
        base = f"assets/readme-ui/{key}."
        item = dict(
            light=base + "light.svg",
            still=base + "still.svg",
            width=960,
            alt=alt,
            href=href,
        )
        if dual:
            item["dark"] = base + "dark.svg"
        return dict(
            component="image-row",
            variant="row",
            align="center",
            props=dict(items=[item]),
        )

    def section(title, children):
        return dict(
            component="expandable-section", props=dict(summary=title, children=children)
        )

    def pages(title, children):
        return [
            section(
                title + (f" · {1+i//10}" if len(children) > 10 else ""),
                children[i : i + 10],
            )
            for i in range(0, len(children), 10)
        ]

    medals = {}
    for row in history.records:
        key = cfg["medals"].get(row.get("medal"))
        if key and "entries" in row:
            medals[row["edition"]] = image(
                (
                    "december"
                    if row["edition"] == cfg["featured"]
                    else "medal-" + row["edition"]
                ),
                MedalCard(row, assets[key] if assets else None),
                "HackerRank Orchestrate · " + history.describe(row),
                row["url"],
            )
    featured = medals.pop(cfg["featured"])
    timeline = image(
        "editions",
        AchievementTimeline(history),
        "Orchestrate · "
        + ", ".join(x["edition"] + " #" + str(x["rank"]) for x in history.records[-6:]),
        dual=True,
    )
    stats = image(
        "hr-summary",
        ProfileStatistics(history, len(certs)),
        f"Best rank #{history.best['rank']} across {len(history.records)} editions. {len(certs)} skill certificates.",
        dual=True,
    )
    rows = [stats]
    for row in reversed(history.records):
        if row["edition"] in medals:
            rows.append(medals[row["edition"]])
        rows.append(
            dict(
                component="rich-text",
                props=dict(items=[[dict(label=history.describe(row), url=row["url"])]]),
            )
        )
    if data["statistics"]:
        rows.append(
            dict(
                component="paragraph",
                props=dict(
                    text=" · ".join(
                        f"{k.title()} {v:,}"
                        for k, v in sorted(data["statistics"].items())
                    )
                ),
            )
        )
    achievements = [
        timeline,
        *pages("Orchestrate · personal best and verified history", rows),
    ]
    badges = [
        image(
            "credential-41" if b["name"] == "SQL" else f"skill-{i}",
            SkillBadge(b, brand),
            f"HackerRank · {b['name']} · {b['stars']} stars",
        )
        for i, b in enumerate(data["badges"])
    ]
    credentials = [
        image(
            "certificate-" + c["id"],
            CertificationCard(c, brand),
            c["name"] + " · Open HackerRank certificate",
            c["url"],
        )
        for c in sorted(certs, key=lambda c: c["name"])
    ]
    return cards, featured, achievements, badges, credentials


def bind(root, doc):
    _, featured, achievements, badges, credentials = layout(root)
    blocks = doc["blocks"]

    def source(b):
        items = b["props"].get("items")
        return (
            items[0].get("light", "") if b["component"] == "image-row" and items else ""
        )

    for i, b in enumerate(blocks):
        if source(b).endswith("/december.light.svg"):
            blocks[i] = featured
        if b["props"].get("summary", "").startswith("HackerRank · SQL Gold"):
            children = b["props"]["children"]
            b["props"][
                "summary"
            ] = "HackerRank · verified badges and skill certificates"
            b["props"]["children"] = [*badges[:1], *children[1:3], *credentials[:8]]
            extra = badges[1:] + credentials[8:]
            for offset in range(0, len(extra), 10):
                blocks.insert(
                    i + 1 + offset // 10,
                    dict(
                        component="expandable-section",
                        props=dict(
                            summary="Additional skills and certificates",
                            children=extra[offset : offset + 10],
                        ),
                    ),
                )
    idx = next(
        i for i, b in enumerate(blocks) if source(b).endswith("/editions.light.svg")
    )
    blocks[idx : idx + 1] = achievements
    return doc
