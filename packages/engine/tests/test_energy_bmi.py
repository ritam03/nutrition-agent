"""E1 (BMR/TDEE) and E3 (BMI bands for Asian Indians)."""

import pytest
from nutrition_engine import (
    ActivityLevel,
    BmiCategory,
    Gender,
    Person,
    bmi,
    bmi_category,
    bmr,
    healthy_weight_range,
    suggest_target_weight,
    tdee,
)


def test_persona_bmr_matches_engine_doc(persona: Person) -> None:
    # 10*90 + 6.25*182 - 5*30 + 5
    assert bmr(persona) == pytest.approx(1892.5)


def test_female_bmr() -> None:
    p = Person(age=40, gender=Gender.FEMALE, height_cm=160, weight_kg=60,
               activity=ActivityLevel.SEDENTARY)
    assert bmr(p) == pytest.approx(600 + 1000 - 200 - 161)


def test_other_gender_uses_average_of_both_equations() -> None:
    kw = dict(age=30, height_cm=170, weight_kg=70, activity=ActivityLevel.SEDENTARY)
    male = bmr(Person(gender=Gender.MALE, **kw))
    female = bmr(Person(gender=Gender.FEMALE, **kw))
    assert bmr(Person(gender=Gender.OTHER, **kw)) == pytest.approx((male + female) / 2)


@pytest.mark.parametrize(
    ("level", "expected"),
    [
        (ActivityLevel.SEDENTARY, 2271.0),
        (ActivityLevel.LIGHT, 2602.2),
        (ActivityLevel.MODERATE, 2933.4),
        (ActivityLevel.VERY, 3264.6),
        (ActivityLevel.EXTRA, 3595.8),
    ],
)
def test_persona_tdee_table(persona: Person, level: ActivityLevel, expected: float) -> None:
    p = Person(**{**persona.__dict__, "activity": level})
    assert tdee(p) == pytest.approx(expected, abs=0.1)


def test_unsure_activity_defaults_one_level_lower(persona: Person) -> None:
    unsure = Person(**{**persona.__dict__, "activity_unsure": True})
    assert tdee(unsure) == pytest.approx(1892.5 * 1.2)


def test_unsure_sedentary_stays_sedentary() -> None:
    p = Person(age=30, gender=Gender.MALE, height_cm=170, weight_kg=70,
               activity=ActivityLevel.SEDENTARY, activity_unsure=True)
    assert tdee(p) == pytest.approx(bmr(p) * 1.2)


def test_persona_bmi(persona: Person) -> None:
    assert bmi(persona.weight_kg, persona.height_cm) == pytest.approx(27.17, abs=0.01)


@pytest.mark.parametrize(
    ("value", "category"),
    [
        (17.99, BmiCategory.UNDERWEIGHT),
        (18.0, BmiCategory.NORMAL),
        (22.9, BmiCategory.NORMAL),
        (22.99, BmiCategory.NORMAL),
        (23.0, BmiCategory.OVERWEIGHT),
        (24.9, BmiCategory.OVERWEIGHT),
        (25.0, BmiCategory.OBESE),
        (40.0, BmiCategory.OBESE),
    ],
)
def test_indian_bmi_bands(value: float, category: BmiCategory) -> None:
    assert bmi_category(value) is category


def test_healthy_weight_range_uses_indian_bands() -> None:
    low, high = healthy_weight_range(182)
    assert low == pytest.approx(18.0 * 1.82**2)
    assert high == pytest.approx(22.9 * 1.82**2)


def test_suggested_target_is_top_of_normal_band_rounded_down(persona: Person) -> None:
    # 22.9 * 1.82^2 = 75.85 -> 75.5 (rounded down to 0.5 kg so BMI stays normal)
    assert suggest_target_weight(persona) == 75.5


def test_suggested_target_none_when_already_normal() -> None:
    p = Person(age=30, gender=Gender.MALE, height_cm=180, weight_kg=70,
               activity=ActivityLevel.LIGHT)
    assert suggest_target_weight(p) is None


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(height_cm=119),
        dict(height_cm=221),
        dict(weight_kg=29),
        dict(weight_kg=251),
        dict(age=0),
    ],
)
def test_person_rejects_out_of_range_measurements(kwargs: dict) -> None:
    base = dict(age=30, gender=Gender.MALE, height_cm=170, weight_kg=70,
                activity=ActivityLevel.LIGHT)
    with pytest.raises(ValueError):
        Person(**{**base, **kwargs})
