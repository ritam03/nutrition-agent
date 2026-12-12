"""E1: BMR (Mifflin-St Jeor) and TDEE, plus E3 BMI helpers."""

import math

from . import constants as c
from .models import ActivityLevel, BmiCategory, Gender, Person

_LEVELS = list(ActivityLevel)


def _mifflin(weight_kg: float, height_cm: float, age: int, male: bool) -> float:
    base = 10 * weight_kg + 6.25 * height_cm - 5 * age
    return base + 5 if male else base - 161


def bmr(person: Person) -> float:
    """kcal/day at rest. 'Other' gender uses the average of the two equations (PRD F1.1)."""
    args = (person.weight_kg, person.height_cm, person.age)
    if person.gender is Gender.MALE:
        return _mifflin(*args, male=True)
    if person.gender is Gender.FEMALE:
        return _mifflin(*args, male=False)
    return (_mifflin(*args, male=True) + _mifflin(*args, male=False)) / 2


def effective_activity(person: Person) -> ActivityLevel:
    """Users overstate activity, so an unsure answer drops one level (never below sedentary)."""
    if not person.activity_unsure:
        return person.activity
    return _LEVELS[max(0, _LEVELS.index(person.activity) - 1)]


def tdee(person: Person) -> float:
    return bmr(person) * c.ACTIVITY_MULTIPLIERS[effective_activity(person)]


def calorie_floor(gender: Gender) -> int:
    return {
        Gender.FEMALE: c.CALORIE_FLOOR_FEMALE,
        Gender.MALE: c.CALORIE_FLOOR_MALE,
        Gender.OTHER: c.CALORIE_FLOOR_OTHER,
    }[gender]


def bmi(weight_kg: float, height_cm: float) -> float:
    return weight_kg / (height_cm / 100) ** 2


def bmi_category(value: float) -> BmiCategory:
    """Asian Indian bands (E3): <18.0, 18.0-22.9, 23.0-24.9, >=25, read as continuous
    ranges (normal is anything below 23.0)."""
    if value < c.BMI_UNDERWEIGHT_BELOW:
        return BmiCategory.UNDERWEIGHT
    if value < c.BMI_OVERWEIGHT_FROM:
        return BmiCategory.NORMAL
    if value < c.BMI_OBESE_FROM:
        return BmiCategory.OVERWEIGHT
    return BmiCategory.OBESE


def weight_at_bmi(value: float, height_cm: float) -> float:
    return value * (height_cm / 100) ** 2


def healthy_weight_range(height_cm: float) -> tuple[float, float]:
    return (weight_at_bmi(c.BMI_UNDERWEIGHT_BELOW, height_cm),
            weight_at_bmi(c.BMI_NORMAL_MAX, height_cm))


def suggest_target_weight(person: Person) -> float | None:
    """Top of the normal band, rounded down to 0.5 kg; None if already at or below it."""
    top = healthy_weight_range(person.height_cm)[1]
    if person.weight_kg <= top:
        return None
    return math.floor(top * 2) / 2
