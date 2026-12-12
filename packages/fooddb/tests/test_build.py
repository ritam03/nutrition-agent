"""Build guards: curation mistakes must fail the build, never ship silently.

Uses a tiny fake INDB workbook, USDA snapshot and curated folder in tmp_path.
"""

import csv
import json
import shutil
from pathlib import Path

import openpyxl
import pytest
from nutrition_fooddb.build import BuildError, build_database, main, referenced_usda_ids
from nutrition_fooddb.sources.usda import load_snapshot, make_snapshot

INDB_HEADER = ["food_code", "food_name", "energy_kcal", "protein_g", "carb_g", "fat_g",
               "freesugar_g", "fibre_g", "sodium_mg"]
CORE_HEADER = ["id", "name", "source_ref", "group", "default_unit", "aliases", "note"]
SNAP_HEADER = ["fdc_id", "description", "kcal", "protein_g", "carbs_g", "fat_g", "fibre_g",
               "sugar_g", "sodium_mg"]


def write_csv(path: Path, header: list[str], rows: list[list[object]]) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


@pytest.fixture
def workspace(tmp_path: Path) -> dict[str, Path]:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(INDB_HEADER)
    ws.append(["ASC096", "Chapati/Roti", 202, 7.1, 36.4, 2.4, 0, 6.6, 4])
    ws.append(["ASC107", "Poori", 738, 1.4, 50, 45, 0, 2, 3])  # flagged: energy density
    ws.append([None, None, None, None, None, None, None, None, None])  # blank row
    ws.append(["X1", "Bad numbers", "n/a", 1, 1, 1, 0, 0, 0])  # non-numeric -> 0 -> flag
    indb = tmp_path / "INDB.xlsx"
    wb.save(indb)

    snapshot = tmp_path / "usda.csv"
    write_csv(snapshot, SNAP_HEADER, [
        [168893, "Wheat flour", 340, 13, 72, 2.5, 10.7, 0.4, 2],
        [171411, "Oil", 884, 0, 0, 100, 0, 0, 0],
        [168746, "Beer", 43, 0.5, 3.6, 0, 0, 0, 4],
    ])

    curated = tmp_path / "curated"
    curated.mkdir()
    write_csv(curated / "core_foods.csv", CORE_HEADER, [
        ["roti", "Roti", "indb:ASC096", "bread", "piece", "roti|chapati", ""],
        ["poori", "Poori", "comp:poori", "bread", "piece", "poori", ""],
        ["beer", "Beer", "usda:168746", "alcohol", "glass", "beer", ""],
    ])
    (curated / "composites.json").write_text(json.dumps({
        "_about": "test",
        "poori": {"name": "Poori", "yield_g": 40,
                  "ingredients": [["usda:168893", 30], ["water", 15], ["usda:171411", 6]]},
    }), encoding="utf-8")
    write_csv(curated / "portions.csv", ["scope", "unit", "grams", "note"], [
        ["*", "g", 1, ""], ["*", "glass", 250, ""],
        ["food:roti", "piece", 40, ""], ["food:poori", "piece", 30, ""],
    ])
    return {"indb": indb, "snapshot": snapshot, "curated": curated}


def build(ws: dict[str, Path]):
    return build_database(ws["indb"], ws["snapshot"], ws["curated"])


def edit_core(ws: dict[str, Path], row: list[object]) -> None:
    with (ws["curated"] / "core_foods.csv").open("a", encoding="utf-8", newline="") as f:
        csv.writer(f).writerow(row)


def test_good_build(workspace: dict[str, Path]) -> None:
    db, report = build(workspace)
    assert report.core == 3
    assert report.flagged == {"implausible_energy_density": 1, "missing_energy": 1}
    assert "indb:ASC096" not in db.foods  # replaced by the core entry
    # poori composite: (30 g flour x 3.40 + 6 g oil x 8.84) / 40 g x 100
    assert db.get("poori").per_100g.kcal == pytest.approx((102 + 53.04) / 40 * 100)
    assert db.get("poori").source == "composite"
    assert db.get("beer").flags == ()  # alcohol skips the energy-vs-macros check


def test_referenced_usda_ids(workspace: dict[str, Path]) -> None:
    assert referenced_usda_ids(workspace["curated"]) == {"168746", "168893", "171411"}


@pytest.mark.parametrize(
    ("row", "message"),
    [
        (["x", "X", "indb:NOPE", "bread", "piece", "x", ""], "not found"),
        (["x", "X", "indb:ASC107", "bread", "piece", "x", ""], "flagged"),
        (["x", "X", "usda:999", "bread", "piece", "x", ""], "missing from snapshot"),
        (["x", "X", "comp:nope", "bread", "piece", "x", ""], "not defined"),
        (["x", "X", "ifct:1", "bread", "piece", "x", ""], "unknown source"),
        (["x", "X", "usda:171411", "fat", "piece", "chapati", ""], "alias"),
        (["x", "X", "usda:171411", "fat", "katori", "x", ""], "default unit"),
        (["roti", "Again", "usda:171411", "fat", "g", "roti2", ""], "duplicate core ids"),
        (["x", "X", "indb:X1", "bread", "g", "x", ""], "flagged"),
    ],
)
def test_curation_errors_fail_the_build(workspace: dict[str, Path], row: list[object],
                                        message: str) -> None:
    edit_core(workspace, row)
    with pytest.raises(BuildError, match=message):
        build(workspace)


def test_core_failing_quality_checks(workspace: dict[str, Path]) -> None:
    # Flour labelled as a non-alcoholic food, but with energy that doesn't match macros.
    write_csv(workspace["snapshot"], SNAP_HEADER, [
        [168893, "Wheat flour", 340, 13, 72, 2.5, 10.7, 0.4, 2],
        [171411, "Oil", 884, 0, 0, 100, 0, 0, 0],
        [168746, "Beer", 43, 0.5, 3.6, 0, 0, 0, 4],
        [1, "Broken", 500, 1, 1, 1, 0, 0, 0],
    ])
    edit_core(workspace, ["x", "X", "usda:1", "bread", "g", "x", ""])
    with pytest.raises(BuildError, match="quality"):
        build(workspace)


def test_composite_with_unknown_ingredient(workspace: dict[str, Path]) -> None:
    path = workspace["curated"] / "composites.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["poori"]["ingredients"].append(["usda:42", 5])
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(BuildError, match="unknown ingredient"):
        build(workspace)


def test_portion_for_unknown_food(workspace: dict[str, Path]) -> None:
    with (workspace["curated"] / "portions.csv").open("a", encoding="utf-8",
                                                      newline="") as f:
        csv.writer(f).writerow(["food:ghost", "piece", 10, ""])
    with pytest.raises(BuildError, match="unknown food"):
        build(workspace)


def test_make_snapshot_from_sr_legacy(tmp_path: Path) -> None:
    sr = tmp_path / "sr"
    sr.mkdir()
    write_csv(sr / "food.csv", ["fdc_id", "data_type", "description"],
              [[173424, "sr_legacy_food", "Egg, hard-boiled"], [1, "sr", "Other"]])
    write_csv(sr / "food_nutrient.csv", ["id", "fdc_id", "nutrient_id", "amount"], [
        [1, 173424, 1008, 155], [2, 173424, 1003, 12.6], [3, 173424, 1004, 10.6],
        [4, 173424, 1005, 1.1], [5, 173424, 1093, 124], [6, 173424, 9999, 1],
        [7, 1, 1008, 10],
    ])
    out = tmp_path / "snap.csv"
    make_snapshot(sr, ["173424"], out)
    snap = load_snapshot(out)
    desc, n = snap["173424"]
    assert desc == "Egg, hard-boiled"
    assert n.kcal == 155 and n.protein_g == 12.6 and n.sodium_mg == 124
    assert n.fibre_g == 0  # missing nutrients become 0


def test_main_writes_database(workspace: dict[str, Path], tmp_path: Path,
                              monkeypatch: pytest.MonkeyPatch,
                              capsys: pytest.CaptureFixture[str]) -> None:
    import nutrition_fooddb.build as b

    monkeypatch.setattr(b, "build_database", lambda: build(workspace))
    out = tmp_path / "out" / "foods.json"
    main(["--out", str(out)])
    assert out.exists()
    assert "3 core" in capsys.readouterr().out


def test_real_curated_files_are_consistent(tmp_path: Path) -> None:
    """The committed core list, composites and portions build against the committed USDA
    snapshot plus a fake INDB with every referenced code (no download needed)."""
    from nutrition_fooddb.paths import CURATED_DIR, USDA_SNAPSHOT

    codes = []
    with (CURATED_DIR / "core_foods.csv").open(encoding="utf-8", newline="") as f:
        codes = [r["source_ref"][5:] for r in csv.DictReader(f)
                 if r["source_ref"].startswith("indb:")]
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(INDB_HEADER)
    for code in codes:
        ws.append([code, f"Dish {code}", 100, 4, 15, 2.5, 0, 1, 10])
    indb = tmp_path / "INDB.xlsx"
    wb.save(indb)
    curated = tmp_path / "curated"
    shutil.copytree(CURATED_DIR, curated)
    db, report = build_database(indb, USDA_SNAPSHOT, curated)
    assert report.core >= 150
