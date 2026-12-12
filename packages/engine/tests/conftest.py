import pytest
from nutrition_engine import ActivityLevel, Gender, Person


@pytest.fixture
def persona() -> Person:
    """The example persona from docs/calorie-engine.md."""
    return Person(
        age=30,
        gender=Gender.MALE,
        height_cm=182,
        weight_kg=90,
        activity=ActivityLevel.LIGHT,
    )
