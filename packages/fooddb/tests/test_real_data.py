"""M2 acceptance on the real built database: "2 roti" and "1 katori dal" return correct kcal.

Expected values are worked out by hand from the source tables, so a change in data or
portions that moves them is caught here.
"""

import pytest
from nutrition_fooddb import FoodDatabase, ItemStatus, estimate_meal
from nutrition_fooddb.build import build_database

pytestmark = pytest.mark.data


def kcal(db: FoodDatabase, text: str) -> float:
    est = estimate_meal(db, text)
    assert not est.unresolved, est.unresolved
    return est.total.kcal


def test_two_roti(real_db: FoodDatabase) -> None:
    # INDB ASC096 chapati 202 kcal/100 g x 2 x 40 g
    assert kcal(real_db, "2 roti") == pytest.approx(161.6, abs=1)


def test_one_katori_dal(real_db: FoodDatabase) -> None:
    # INDB ASC155 mixed dal 62 kcal/100 g x 150 g
    assert kcal(real_db, "1 katori dal") == pytest.approx(93, abs=1)


@pytest.mark.parametrize(
    ("text", "low", "high"),
    [
        ("1 boiled egg", 70, 85),  # USDA 155 kcal/100 g x 50 g
        ("1 glass milk", 140, 160),  # USDA whole milk 61 kcal/100 g x 250 g
        ("1 cup chai", 65, 90),
        ("1 samosa", 220, 290),
        ("1 poori", 100, 130),
        ("1 tsp ghee", 35, 45),
        ("1 katori rice", 140, 165),
        ("1 banana", 80, 100),
    ],
)
def test_everyday_portions_are_plausible(real_db: FoodDatabase, text: str, low: float,
                                         high: float) -> None:
    assert low <= kcal(real_db, text) <= high


@pytest.mark.parametrize(
    ("text", "food_id"),
    [
        ("दो रोटी", "roti"),
        ("ভাত", "rice"),
        ("মাছের ঝোল", "macher_jhol"),
        ("dahi", "curd"),
        ("doi", "curd"),
        ("chole", "chole"),
        ("cholar dal", "chana_dal"),
        ("luchi", "luchi"),
        ("muri", "muri"),
        ("egg", "boiled_egg"),
        ("chapathi", "roti"),
    ],
)
def test_aliases_resolve(real_db: FoodDatabase, text: str, food_id: str) -> None:
    item = estimate_meal(real_db, text).items[0]
    assert item.food is not None and item.food.id == food_id


def test_unknown_dish_is_asked_not_guessed(real_db: FoodDatabase) -> None:
    item = estimate_meal(real_db, "aloo posto").items[0]
    assert item.status is ItemStatus.UNKNOWN_FOOD


def test_implausible_indb_entries_are_hidden(real_db: FoodDatabase) -> None:
    poori = real_db.get("indb:ASC107")  # 738 kcal/100 g: all frying oil counted
    assert poori.flags and not poori.usable
    assert all(not h.food.id.startswith("indb:ASC107") for h in real_db.search("poori"))


def test_core_foods_all_have_portions(real_db: FoodDatabase) -> None:
    for food in real_db.foods.values():
        if food.core:
            assert real_db.portions.grams_per_unit(food, food.default_unit) is not None


def test_build_is_reproducible(real_db: FoodDatabase) -> None:
    db, report = build_database()
    assert report.core == sum(f.core for f in real_db.foods.values())
    assert db.get("roti") == real_db.get("roti")
