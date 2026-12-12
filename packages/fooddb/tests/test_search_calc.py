from pathlib import Path

import pytest
from nutrition_fooddb import FoodDatabase, ItemStatus, PortionRule, PortionTable, estimate_meal
from nutrition_fooddb.quality import (
    FLAG_ATWATER,
    FLAG_ENERGY_DENSITY,
    FLAG_MACROS_EXCEED_WEIGHT,
    FLAG_MISSING_ENERGY,
    check_basic,
    check_dish,
)
from nutrition_fooddb.sources.indb import name_aliases

from .conftest import n


def test_exact_alias_beats_fuzzy(tiny_db: FoodDatabase) -> None:
    hits = tiny_db.search("chapati")
    assert hits[0].food.id == "roti"
    assert hits[0].score == 100


def test_script_aliases(tiny_db: FoodDatabase) -> None:
    assert tiny_db.search("रोटी")[0].food.id == "roti"


def test_typo_is_found_with_lower_score(tiny_db: FoodDatabase) -> None:
    hit = tiny_db.search("chapathi")[0]
    assert hit.food.id == "roti"
    assert 85 <= hit.score < 100


def test_flagged_foods_are_hidden(tiny_db: FoodDatabase) -> None:
    assert all(h.food.id != "indb:X2" for h in tiny_db.search("fried thing"))


def test_non_core_food_found_by_name(tiny_db: FoodDatabase) -> None:
    assert tiny_db.search("bharwa karela")[0].food.id == "indb:X1"


def test_empty_query(tiny_db: FoodDatabase) -> None:
    assert tiny_db.search("  ") == []


def test_portion_lookup_order(tiny_db: FoodDatabase) -> None:
    p = tiny_db.portions
    assert p.grams_per_unit(tiny_db.get("roti"), "piece") == 40  # food rule
    assert p.grams_per_unit(tiny_db.get("dal"), "katori") == 160  # group rule
    assert p.grams_per_unit(tiny_db.get("roti"), "katori") == 150  # global rule
    assert p.grams_per_unit(tiny_db.get("dal"), "piece") is None
    assert p.units_for(tiny_db.get("roti")) == ["g", "piece", "katori"]


@pytest.mark.parametrize("rule", [PortionRule("*", "bucket", 1), PortionRule("*", "g", 0)])
def test_bad_portion_rules_rejected(rule: PortionRule) -> None:
    with pytest.raises(ValueError):
        PortionTable([rule])


def test_estimate_meal(tiny_db: FoodDatabase) -> None:
    est = estimate_meal(tiny_db, "2 roti, 1 katori dal")
    assert [i.status for i in est.items] == [ItemStatus.OK, ItemStatus.OK]
    assert est.items[0].grams == 80
    assert est.items[1].grams == 160
    assert est.total.kcal == pytest.approx(160 + 99.2)
    assert est.unresolved == ()


def test_unknown_food_is_not_guessed(tiny_db: FoodDatabase) -> None:
    est = estimate_meal(tiny_db, "2 momos")
    assert est.items[0].status is ItemStatus.UNKNOWN_FOOD
    assert est.total.kcal == 0
    assert len(est.unresolved) == 1


def test_weight_unit_without_amount_asks(tiny_db: FoodDatabase) -> None:
    item = estimate_meal(tiny_db, "paneer").items[0]
    assert item.status is ItemStatus.NEEDS_UNIT
    assert estimate_meal(tiny_db, "100 g paneer").items[0].nutrients.kcal == 300


def test_unit_without_portion_asks(tiny_db: FoodDatabase) -> None:
    item = estimate_meal(tiny_db, "2 piece dal").items[0]
    assert item.status is ItemStatus.NEEDS_UNIT
    assert item.food.id == "dal"


def test_non_core_food_without_unit_asks(tiny_db: FoodDatabase) -> None:
    item = estimate_meal(tiny_db, "bharwa karela").items[0]
    assert item.status is ItemStatus.NEEDS_UNIT


def test_save_and_load_round_trip(tiny_db: FoodDatabase, tmp_path: Path) -> None:
    path = tmp_path / "foods.json"
    tiny_db.save(path)
    loaded = FoodDatabase.load(path)
    assert loaded.get("roti") == tiny_db.get("roti")
    assert loaded.search("दाल")[0].food.id == "dal"


def test_load_rejects_old_format(tmp_path: Path) -> None:
    path = tmp_path / "foods.json"
    path.write_text('{"format_version": 0}', encoding="utf-8")
    with pytest.raises(ValueError):
        FoodDatabase.load(path)


# --- quality checks ----------------------------------------------------------------------

def test_quality_flags() -> None:
    assert check_dish(n(200, 7, 36, 2.4)) == ()
    assert FLAG_ENERGY_DENSITY in check_dish(n(738, 1.4, 50, 58))
    assert FLAG_ATWATER in check_basic(n(33, 10.5, 2, 1))  # INDB spinach soup
    assert FLAG_MISSING_ENERGY in check_basic(n(0))
    assert FLAG_MACROS_EXCEED_WEIGHT in check_basic(n(900, 50, 40, 40))
    assert check_basic(n(43, 0.5, 3.6, 0), alcoholic=True) == ()  # beer


def test_indb_name_aliases() -> None:
    assert name_aliases("Washed moong dal (Dhuli moong ki dal)") == (
        "Washed moong dal", "Dhuli moong ki dal")
    assert name_aliases("Chapati/Roti") == ("Chapati", "Roti")
