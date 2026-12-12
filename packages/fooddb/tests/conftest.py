import pytest
from nutrition_engine import Nutrients
from nutrition_fooddb import Food, FoodDatabase, PortionRule, PortionTable
from nutrition_fooddb.paths import FOODS_JSON


def n(kcal: float, p: float = 0, c: float = 0, f: float = 0) -> Nutrients:
    return Nutrients(kcal=kcal, protein_g=p, carbs_g=c, fat_g=f, fibre_g=0, sugar_g=0,
                     sodium_mg=0)


@pytest.fixture
def tiny_db() -> FoodDatabase:
    """A hand-made database so unit tests don't need the INDB download."""
    foods = [
        Food("roti", "Roti", "indb", "indb:ASC096", n(200, 7, 36, 2.4), group="bread",
             aliases=("roti", "chapati", "रोटी"), core=True, default_unit="piece"),
        Food("dal", "Dal", "indb", "indb:ASC155", n(62, 2.5, 8, 2), group="dal",
             aliases=("dal", "daal", "दाल"), core=True, default_unit="katori"),
        Food("paneer", "Paneer", "usda", "usda:1", n(300, 16, 22, 15), group="dairy",
             aliases=("paneer",), core=True, default_unit="g"),
        Food("indb:X1", "Bharwa karela", "indb", "X1", n(160, 1.4, 20, 8)),
        Food("indb:X2", "Fried thing", "indb", "X2", n(700, 2, 10, 70),
             flags=("implausible_energy_density",)),
    ]
    portions = PortionTable([
        PortionRule("*", "g", 1), PortionRule("*", "katori", 150),
        PortionRule("group:dal", "katori", 160), PortionRule("food:roti", "piece", 40),
    ])
    return FoodDatabase(foods, portions)


@pytest.fixture(scope="session")
def real_db() -> FoodDatabase:
    if not FOODS_JSON.exists():
        pytest.skip("built food database missing: run fooddb-download && fooddb-build")
    return FoodDatabase.load(FOODS_JSON)
