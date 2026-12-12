"""USDA FoodData Central (public domain).

The values we use are kept in data/usda_snapshot.csv, generated once by `make_snapshot` from
the SR Legacy CSV download (plus the FDC API for foods outside SR Legacy, e.g. paneer).
"""

import csv
import json
import os
import urllib.request
from collections.abc import Iterable
from pathlib import Path

from nutrition_engine import Nutrients

# FDC nutrient ids -> our fields
NUTRIENT_IDS = {
    "1008": "kcal",
    "1003": "protein_g",
    "1005": "carbs_g",
    "1004": "fat_g",
    "1079": "fibre_g",
    "2000": "sugar_g",
    "1093": "sodium_mg",
}
FIELDS = ["fdc_id", "description", *NUTRIENT_IDS.values()]


def load_snapshot(path: Path) -> dict[str, tuple[str, Nutrients]]:
    out: dict[str, tuple[str, Nutrients]] = {}
    with path.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            n = Nutrients(**{k: float(r[k] or 0) for k in NUTRIENT_IDS.values()})
            out[r["fdc_id"]] = (r["description"], n)
    return out


def _from_sr_legacy(sr_dir: Path, ids: set[str]) -> dict[str, dict[str, object]]:
    rows: dict[str, dict[str, object]] = {}
    with (sr_dir / "food.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["fdc_id"] in ids:
                rows[r["fdc_id"]] = {"fdc_id": r["fdc_id"], "description": r["description"]}
    with (sr_dir / "food_nutrient.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["fdc_id"] in rows and r["nutrient_id"] in NUTRIENT_IDS:
                rows[r["fdc_id"]][NUTRIENT_IDS[r["nutrient_id"]]] = float(r["amount"])
    return rows


def _from_api(fdc_id: str) -> dict[str, object]:
    key = os.environ.get("FDC_API_KEY", "DEMO_KEY")
    url = f"https://api.nal.usda.gov/fdc/v1/food/{fdc_id}?api_key={key}"
    with urllib.request.urlopen(url, timeout=30) as resp:  # noqa: S310 - fixed https host
        data = json.load(resp)
    row: dict[str, object] = {"fdc_id": fdc_id, "description": data["description"]}
    for item in data.get("foodNutrients", []):
        nid = str(item.get("nutrient", {}).get("id", ""))
        if nid in NUTRIENT_IDS and "amount" in item:
            row[NUTRIENT_IDS[nid]] = float(item["amount"])
    return row


def make_snapshot(sr_dir: Path, ids: Iterable[str], out: Path) -> None:
    wanted = set(ids)
    rows = _from_sr_legacy(sr_dir, wanted)
    for missing in sorted(wanted - rows.keys()):
        rows[missing] = _from_api(missing)
    with out.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, restval="")
        writer.writeheader()
        for key in sorted(rows, key=int):
            writer.writerow(rows[key])
