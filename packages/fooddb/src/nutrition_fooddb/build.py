"""Build the foods table: INDB recipes + USDA snapshot + composites + the reviewed core list.

Fails loudly on any curation error (unknown source, a core food pointing at a flagged
record, duplicate aliases, a default unit with no portion), so bad data never ships.

Usage: fooddb-build                 build data/processed/foods.json
       fooddb-build --usda-snapshot regenerate data/usda_snapshot.csv from SR Legacy
"""

import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from nutrition_engine import Nutrients, total_nutrients

from .database import FoodDatabase
from .models import BuildReport, Food
from .paths import (
    CURATED_DIR,
    FOODS_JSON,
    INDB_XLSX,
    USDA_SNAPSHOT,
    USDA_SR_DIR,
)
from .portions import PortionTable
from .quality import check_basic
from .sources.indb import load_indb
from .sources.usda import load_snapshot, make_snapshot
from .text import normalize


class BuildError(ValueError):
    pass


def _read_core(curated: Path) -> list[dict[str, str]]:
    with (curated / "core_foods.csv").open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _read_composites(curated: Path) -> dict[str, dict]:
    data = json.loads((curated / "composites.json").read_text(encoding="utf-8"))
    return {k: v for k, v in data.items() if not k.startswith("_")}


def referenced_usda_ids(curated: Path = CURATED_DIR) -> set[str]:
    ids = {r["source_ref"].split(":", 1)[1] for r in _read_core(curated)
           if r["source_ref"].startswith("usda:")}
    for comp in _read_composites(curated).values():
        ids |= {ref.split(":", 1)[1] for ref, _ in comp["ingredients"] if ref != "water"}
    return ids


def _composite(comp_id: str, spec: dict, usda: dict[str, tuple[str, Nutrients]]) -> Nutrients:
    parts = []
    for ref, grams in spec["ingredients"]:
        if ref == "water":
            continue
        source, _, code = ref.partition(":")
        if source != "usda" or code not in usda:
            raise BuildError(f"composite {comp_id}: unknown ingredient {ref}")
        parts.append(usda[code][1].scaled(grams / 100))
    return total_nutrients(parts).scaled(100 / spec["yield_g"])


def build_database(indb_path: Path = INDB_XLSX, snapshot: Path = USDA_SNAPSHOT,
                   curated: Path = CURATED_DIR) -> tuple[FoodDatabase, BuildReport]:
    usda = load_snapshot(snapshot)
    indb = {f.id: f for f in load_indb(indb_path)}
    composites = _read_composites(curated)
    portions = PortionTable.load(curated / "portions.csv")

    core: list[Food] = []
    replaced: set[str] = set()
    seen_alias: dict[str, str] = {}
    for row in _read_core(curated):
        source, _, code = row["source_ref"].partition(":")
        if source == "indb":
            base = indb.get(row["source_ref"])
            if base is None:
                raise BuildError(f"{row['id']}: INDB code {code} not found")
            if base.flags:
                raise BuildError(f"{row['id']}: INDB {code} is flagged {base.flags}; "
                                 "use a composite or another source")
            per_100g, replaced = base.per_100g, replaced | {base.id}
        elif source == "usda":
            if code not in usda:
                raise BuildError(f"{row['id']}: USDA {code} missing from snapshot; "
                                 "run fooddb-build --usda-snapshot")
            per_100g = usda[code][1]
        elif source == "comp":
            if code not in composites:
                raise BuildError(f"{row['id']}: composite {code} not defined")
            per_100g = _composite(code, composites[code], usda)
        else:
            raise BuildError(f"{row['id']}: unknown source {source!r}")

        flags = check_basic(per_100g, alcoholic=row["group"] == "alcohol")
        if flags:
            raise BuildError(f"{row['id']}: fails quality checks {flags}")
        aliases = tuple(a.strip() for a in row["aliases"].split("|") if a.strip())
        for alias in aliases:
            key = normalize(alias)
            if key in seen_alias and seen_alias[key] != row["id"]:
                raise BuildError(f"alias {alias!r} used by both {seen_alias[key]} and "
                                 f"{row['id']}")
            seen_alias[key] = row["id"]
        food = Food(id=row["id"], name=row["name"], source={"comp": "composite"}.get(source,
                    source), source_ref=row["source_ref"], per_100g=per_100g,
                    group=row["group"] or None, aliases=aliases, core=True,
                    default_unit=row["default_unit"] or None, note=row.get("note") or "")
        if food.default_unit and portions.grams_per_unit(food, food.default_unit) is None:
            raise BuildError(f"{food.id}: no portion for default unit {food.default_unit!r}")
        core.append(food)

    ids = [f.id for f in core]
    if len(ids) != len(set(ids)):
        dupes = [i for i, n in Counter(ids).items() if n > 1]
        raise BuildError(f"duplicate core ids: {dupes}")
    for rule in portions.rules:
        if rule.scope.startswith("food:") and rule.scope[5:] not in ids:
            raise BuildError(f"portion rule for unknown food {rule.scope}")

    others = [f for f in indb.values() if f.id not in replaced]
    flagged = Counter(flag for f in others for flag in f.flags)
    db = FoodDatabase([*core, *others], portions)
    return db, BuildReport(total=len(db.foods), core=len(core), flagged=dict(flagged))


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--usda-snapshot", action="store_true",
                        help="regenerate the USDA snapshot from the SR Legacy download")
    parser.add_argument("--out", type=Path, default=FOODS_JSON)
    args = parser.parse_args(argv)
    if args.usda_snapshot:
        make_snapshot(USDA_SR_DIR, referenced_usda_ids(), USDA_SNAPSHOT)
        print(f"wrote {USDA_SNAPSHOT}")
    db, report = build_database()
    db.save(args.out)
    hidden = sum(1 for f in db.foods.values() if not f.usable)
    print(f"wrote {args.out}: {report.total} foods ({report.core} core), "
          f"{hidden} hidden by quality flags: {report.flagged}")


if __name__ == "__main__":
    main()
