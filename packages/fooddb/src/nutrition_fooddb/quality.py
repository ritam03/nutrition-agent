"""Automatic plausibility checks. A flagged food is hidden from search until reviewed.

Thresholds are PROVISIONAL and documented in docs/decisions.md.
"""

from nutrition_engine import Nutrients

# INDB counts all frying oil as eaten, which pushes fried dishes to 600-800 kcal/100 g.
# Real dishes, even dense sweets like ladoo (~500), stay below this.
MAX_DISH_KCAL_PER_100G = 550.0
# Energy should match 4/4/9 kcal per g of protein/carbs/fat within this tolerance.
ATWATER_TOLERANCE_FRACTION = 0.2
ATWATER_TOLERANCE_KCAL = 25.0

FLAG_ENERGY_DENSITY = "implausible_energy_density"
FLAG_ATWATER = "energy_macro_mismatch"
FLAG_MISSING_ENERGY = "missing_energy"
FLAG_MACROS_EXCEED_WEIGHT = "macros_exceed_weight"


def check_dish(n: Nutrients) -> tuple[str, ...]:
    """Checks for cooked dishes (INDB). Pure ingredients like oil are exempt from density."""
    flags = list(check_basic(n))
    if n.kcal > MAX_DISH_KCAL_PER_100G:
        flags.append(FLAG_ENERGY_DENSITY)
    return tuple(flags)


def check_basic(n: Nutrients, alcoholic: bool = False) -> tuple[str, ...]:
    """alcoholic: skip the energy-vs-macros check, since alcohol (7 kcal/g) is not a macro."""
    flags: list[str] = []
    if n.kcal <= 0:
        flags.append(FLAG_MISSING_ENERGY)
    if n.protein_g + n.carbs_g + n.fat_g > 100.5:
        flags.append(FLAG_MACROS_EXCEED_WEIGHT)
    atwater = 4 * n.protein_g + 4 * n.carbs_g + 9 * n.fat_g
    tolerance = max(ATWATER_TOLERANCE_KCAL, ATWATER_TOLERANCE_FRACTION * n.kcal)
    if n.kcal > 0 and not alcoholic and abs(n.kcal - atwater) > tolerance:
        flags.append(FLAG_ATWATER)
    return tuple(flags)
