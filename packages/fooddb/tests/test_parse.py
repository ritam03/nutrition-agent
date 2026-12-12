import pytest
from nutrition_fooddb import parse_meal_text
from nutrition_fooddb.text import normalize


def one(text: str):
    items = parse_meal_text(text)
    assert len(items) == 1, items
    return items[0]


@pytest.mark.parametrize(
    ("text", "qty", "unit", "food"),
    [
        ("2 roti", 2, None, "roti"),
        ("2 rotis", 2, None, "roti"),
        ("1 katori dal", 1, "katori", "dal"),
        ("half glass milk", 0.5, "glass", "milk"),
        ("1/2 katori rice", 0.5, "katori", "rice"),
        ("1 1/2 plate poha", 1.5, "plate", "poha"),
        ("1.5 cup chai", 1.5, "cup", "chai"),
        ("200g paneer", 200, "g", "paneer"),
        ("250 ml milk", 250, "ml", "milk"),
        ("2 pcs samosa", 2, "piece", "samosa"),
        ("a samosa", 1, None, "samosa"),
        ("do roti", 2, None, "roti"),
        ("dedh katori chawal", 1.5, "katori", "chawal"),
        ("aadha glass doodh", 0.5, "glass", "doodh"),
        ("dal 1 katori", 1, "katori", "dal"),
        ("roti 3", 3, None, "roti"),
        ("roti x2", 2, None, "roti"),
        ("2 glasses of water", 2, "glass", "water"),
        ("1 chammach ghee", 1, "tsp", "ghee"),
        ("दो रोटी", 2, None, "रोटी"),
        ("एक कटोरी दाल", 1, "katori", "दाल"),
        ("২ টা রুটি", 2, None, "রুটি"),
        ("দুটো রুটি", 2, None, "রুটি"),
        ("२ रोटी", 2, None, "रोटी"),
        ("2 roti.", 2, None, "roti"),
    ],
)
def test_single_items(text: str, qty: float, unit: str | None, food: str) -> None:
    item = one(text)
    assert item.quantity == pytest.approx(qty)
    assert item.unit == unit
    assert item.food_text == food
    assert item.quantity_given


def test_no_quantity_defaults_to_one_and_says_so() -> None:
    item = one("bhindi")
    assert item.quantity == 1
    assert not item.quantity_given


def test_meal_label_and_separators() -> None:
    items = parse_meal_text("Lunch: 2 roti, dal and bhindi + 1 glass lassi")
    assert [i.food_text for i in items] == ["roti", "dal", "bhindi", "lassi"]


@pytest.mark.parametrize("text", ["3 idli with sambar", "3 idli ke saath sambar",
                                  "3 idli aur sambar", "3 idli और sambar"])
def test_with_and_hindi_separators(text: str) -> None:
    assert [i.food_text for i in parse_meal_text(text)] == ["idli", "sambar"]


def test_times_are_not_quantities() -> None:
    item = one("samosa at 5")
    assert item.quantity == 1
    assert item.food_text == "samosa"
    assert one("chai at 5:30 pm").food_text == "chai"


def test_one_and_a_half() -> None:
    item = one("one and a half roti")
    assert item.quantity == 1.5


def test_empty_and_junk_segments_are_dropped() -> None:
    assert parse_meal_text(" , ,") == []
    assert parse_meal_text("2") == []
    assert parse_meal_text("a") == []


def test_normalize() -> None:
    assert normalize("  Rotis, DAL! ") == "roti dal"
    assert normalize("glass") == "glass"
    assert normalize("২ রুটি") == "2 রুটি"
    assert normalize("Bull's eye") == "bull eye"
