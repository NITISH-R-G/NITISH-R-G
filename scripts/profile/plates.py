"""Build the profile's editorial image-row sources from the reviewed artwork and snapshot."""

import json
from hashlib import sha256
import re
from xml.etree import ElementTree

from readme_ui.editorial import Motion, history, logo, strip, heatmap
from readme_ui.showcase import PortraitHero, CompetitionCard, RankingCard, BrandCard
from readme_ui.privacy import scan
from achievements import layout


def artwork(root, profile, *, reuse_static=False):
    source = root / "profile"
    cache = root / "assets/evidence"
    manifest = json.loads((cache / "manifest.json").read_text(encoding="utf8"))
    assets = {}
    for key, entry in manifest.items():
        if not re.fullmatch(r"[a-f0-9]{24}\.(png|gif|jpeg|svg|webp)", entry["path"]):
            raise ValueError("Unexpected source filename")
        data = (cache / entry["path"]).read_bytes()
        if sha256(data).hexdigest() != entry["sha256"]:
            raise ValueError(f"Changed source asset: {key}")
        assets[key] = data
    specs = json.loads((source / "plates.json").read_text(encoding="utf8"))
    rules = [(r["name"], re.compile(r["pattern"])) for r in profile["privacy"]["rules"]]
    if scan(json.dumps(specs, ensure_ascii=False), rules):
        raise ValueError("Check privacy rules in plates.json")
    snapshot = json.loads(
        (root / "assets/profile/data/activity.json").read_text(encoding="utf8")
    )
    activity = snapshot["lastYear"]
    for key, period in (("role-7", "auric"), ("role-9", "code")):
        specs[key]["detail"] = (
            snapshot["display"][period + "Period"] + " · " + snapshot["display"][period]
        )
    specs["study-37"]["detail"] = snapshot["display"]["iitPeriod"]
    specs["study-38"]["detail"] = snapshot["display"]["sietPeriod"]
    ranks = {
        row["edition"]: row["rank"]
        for row in json.loads(
            (root / "assets/profile/data/hackerrank.json").read_bytes()
        )["results"]
    }
    for key, month in (("award-1", "2026-06"), ("award-2", "2026-08")):
        specs[key]["label"] = f"#{ranks[month]}"
    for key, (card, dual) in layout(root, assets)[0].items():
        specs.pop(key, None)
        for mode in (["light", "dark", "still"] if dual else ["light", "still"]):
            opts = (
                {"ink": "#101010", "paper": "#eeeeee"}
                if dual and mode == "light"
                else {}
            )
            if mode == "still":
                opts["motion"] = Motion(style="static")
            image = card.render(**opts)
            ElementTree.fromstring(image)
            yield f"{profile['asset_dir']}/{key}.{mode}.svg", image
    for key, spec in specs.items():
        if not re.fullmatch("[a-z0-9-]+", key):
            raise ValueError("Invalid artwork key")
        kind = spec.pop("kind")
        for mode in (
            ["light", "still"]
            if kind in ("cover", "competition", "brand")
            else ["light", "dark", "still"]
        ):
            path = f"{profile['asset_dir']}/{key}.{mode}.svg"
            if (
                reuse_static
                and key not in ("award-1", "award-2", "study-38")
                and kind not in ("history", "heatmap", "brand")
                and (root / path).is_file()
            ):
                yield path, (root / path).read_text("utf8")
                continue
            options = (
                dict(ink="#101010", paper="#eeeeee")
                if mode == "light" and kind not in ("cover", "competition", "brand")
                else {}
            )
            if mode == "still":
                options["motion"] = Motion(style="static")
            if kind == "cover":
                options.setdefault("motion", Motion(duration=1.45))
                image = PortraitHero(
                    spec["name_text"],
                    assets["portrait"],
                    (spec["role"], spec["caption"]),
                    **options,
                ).render()
            elif kind == "competition":
                image = CompetitionCard(
                    **spec, medal=assets["medal"], **options
                ).render()
            elif kind == "ranking":
                image = RankingCard(**spec, **options).render()
            elif kind == "brand":
                config = dict(spec)
                config["asset"] = assets[config["asset"]]
                image = BrandCard(**config, **options).render()
            elif kind == "heatmap":
                image = heatmap(
                    activity["weeks"],
                    activity["firstDay"],
                    activity["lastDay"],
                    **options,
                )
            elif kind == "history":
                image = history(
                    activity["weeks"],
                    updated=snapshot["display"]["updated"],
                    metric=f"{activity['totalContributions']:,}",
                    **spec,
                    **options,
                )
            elif kind == "logo":
                icon = spec["icon"]
                if not re.fullmatch("[a-z]+", icon):
                    raise ValueError("Invalid icon")
                doc = ElementTree.parse(source / "icons" / (icon + ".svg"))
                image = logo(
                    doc.findtext("{*}title"), doc.find("{*}path").get("d"), **options
                )
            elif kind == "strip":
                options.setdefault(
                    "motion",
                    Motion(
                        duration=0.85,
                        intensity=0.45,
                        style="fade" if spec.get("steps") else "lift",
                    ),
                )
                image = strip(**spec, **options)
            else:
                raise ValueError(kind)
            ElementTree.fromstring(image)
            yield f"{profile['asset_dir']}/{key}.{mode}.svg", image
