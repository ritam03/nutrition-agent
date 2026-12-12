"""E11: food + grams -> nutrients. Values per 100 g come from the foods table only."""

import pytest
from nutrition_engine import FoodNutrients, Nutrients, nutrients_for, total_nutrients

ROTI = FoodNutrients(
    food_id="indb:ASC096",
    per_100g=Nutrients(kcal=202, protein_g=7.1, carbs_g=36.4, fat_g=2.4, fibre_g=6.6,
                       sugar_g=0.0, sodium_mg=4.0),
)


def test_scales_linearly_with_grams() -> None:
    n = nutrients_for(ROTI, 80)
    assert n.kcal == pytest.approx(161.6)
    assert n.protein_g == pytest.approx(5.68)
    assert n.sodium_mg == pytest.approx(3.2)


def test_zero_grams_is_zero() -> None:
    assert nutrients_for(ROTI, 0) == Nutrients.zero()


@pytest.mark.parametrize("grams", [-1, 5001])
def test_rejects_implausible_grams(grams: float) -> None:
    with pytest.raises(ValueError):
        nutrients_for(ROTI, grams)


def test_total_adds_every_field() -> None:
    one = nutrients_for(ROTI, 40)
    n = total_nutrients([one, one])
    assert n.kcal == pytest.approx(161.6)
    assert n.fibre_g == pytest.approx(2 * one.fibre_g)
    assert n.sodium_mg == pytest.approx(2 * one.sodium_mg)


def test_total_of_nothing_is_zero() -> None:
    assert total_nutrients([]) == Nutrients.zero()


def test_rounded_for_display() -> None:
    r = nutrients_for(ROTI, 80).rounded()
    assert r.kcal == 162
    assert r.protein_g == 5.7


def test_negative_nutrient_values_are_rejected() -> None:
    with pytest.raises(ValueError):
        Nutrients(kcal=-1, protein_g=0, carbs_g=0, fat_g=0, fibre_g=0, sugar_g=0, sodium_mg=0)
