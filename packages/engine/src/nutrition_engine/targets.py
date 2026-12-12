"""Goal check and daily targets: Inputs -> Safety -> BMR -> TDEE -> Offset -> Targets.

Rule E2: if a goal is unsafe we extend the deadline; we never deepen the deficit.
"""

import math
from dataclasses import dataclass

from . import constants as c
from .energy import (
    bmi,
    bmi_category,
    bmr,
    calorie_floor,
    effective_activity,
    healthy_weight_range,
    tdee,
)
from .models import (
    Audit,
    BmiCategory,
    Goal,
    GoalType,
    HealthScreen,
    LimitingRule,
    Pace,
    Person,
    TargetResult,
    Targets,
    UnsafeTargetWeight,
)
from .safety import screen


def round_half_up(x: float) -> int:
    """Python's round() is banker's rounding (1892.5 -> 1892); users expect 1893."""
    return math.floor(x + 0.5)


def compute_targets(person: Person, goal: Goal, health: HealthScreen) -> TargetResult:
    """The only way to get calorie targets. Screening always runs first."""
    screening = screen(person, health)
    if not screening.allows(goal.type):
        return TargetResult(screening, None)
    _check_target_weight(person, goal)

    bmr_value = bmr(person)
    tdee_value = tdee(person)
    floor = calorie_floor(person.gender)
    calcs: dict[str, object] = {
        "bmr": bmr_value,
        "bmr_formula": "Mifflin-St Jeor",
        "activity_used": str(effective_activity(person)),
        "activity_multiplier": c.ACTIVITY_MULTIPLIERS[effective_activity(person)],
        "tdee": tdee_value,
        "floor_kcal": floor,
    }

    if goal.type is GoalType.MAINTAIN:
        offset = _Offset(0.0, None, None, True, ())
        calcs["daily_offset_formula"] = "maintenance: target = TDEE"
    elif goal.type is GoalType.LOSE:
        offset = _loss_offset(person, goal, tdee_value, floor, calcs)
    else:
        offset = _gain_offset(person, goal, calcs)

    # Never below the floor, whatever the goal (E2).
    kcal_exact = max(tdee_value + offset.kcal, float(floor))
    kcal = max(floor, round_half_up(kcal_exact))
    calcs["kcal_exact"] = kcal_exact

    protein, protein_range = _protein(person, goal)
    fat = round_half_up(kcal * c.FAT_FRACTION_OF_KCAL / 9)
    carbs = max(0, round_half_up((kcal - protein * 4 - fat * 9) / 4))
    fibre = round_half_up(max(c.FIBRE_MIN_G, kcal / 1000 * c.FIBRE_G_PER_1000_KCAL))

    targets = Targets(
        bmr=round_half_up(bmr_value),
        tdee=round_half_up(tdee_value),
        kcal_per_day=kcal,
        weekly_kcal=round_half_up(kcal_exact * 7),
        daily_offset_kcal=round_half_up(kcal_exact - tdee_value),
        floor_kcal=floor,
        protein_g=protein,
        protein_range_g=protein_range,
        fat_g=fat,
        carbs_g=carbs,
        fibre_g=fibre,
        water_ml=_water_ml(person.weight_kg),
        expected_weekly_change_kg=round((kcal_exact - tdee_value) * 7 / c.KCAL_PER_KG, 3),
        deadline_days=offset.days,
        requested_deadline_days=goal.deadline_days,
        deadline_extended=goal.deadline_days is not None and offset.limiting is not None,
        limiting_rule=offset.limiting,
        goal_achievable=offset.achievable,
        warnings=offset.warnings,
        audit=Audit.of(_inputs(person, goal, health), calcs),
    )
    return TargetResult(screening, targets)


@dataclass(frozen=True)
class _Offset:
    kcal: float  # signed daily offset from TDEE (negative = deficit)
    days: int | None
    limiting: LimitingRule | None
    achievable: bool
    warnings: tuple[str, ...]


def _check_target_weight(person: Person, goal: Goal) -> None:
    if goal.type is GoalType.MAINTAIN or goal.target_weight_kg is None:
        return
    low, high = healthy_weight_range(person.height_cm)
    target = goal.target_weight_kg
    if goal.type is GoalType.LOSE:
        if target >= person.weight_kg:
            raise ValueError("a loss target must be below the current weight")
        if target < low:
            raise UnsafeTargetWeight(f"target is below a healthy BMI; minimum {low:.1f} kg", low)
    else:
        if target <= person.weight_kg:
            raise ValueError("a gain target must be above the current weight")
        if target > high:
            raise UnsafeTargetWeight(f"target is above a healthy BMI; maximum {high:.1f} kg",
                                     high)


def _days_needed(total_kcal: float, daily: float) -> int:
    # round() first so 77000 / 458.333... does not ceil to 169 from float noise.
    return math.ceil(round(total_kcal / daily, 6))


def _loss_offset(person: Person, goal: Goal, tdee_value: float, floor: int,
                 calcs: dict[str, object]) -> _Offset:
    assert goal.target_weight_kg is not None
    total = (person.weight_kg - goal.target_weight_kg) * c.KCAL_PER_KG
    if goal.deadline_days is not None:
        required = total / goal.deadline_days
    else:
        rate = (person.weight_kg * c.MAX_WEEKLY_LOSS_FRACTION if goal.pace is Pace.MAX
                else c.LOSS_PACE_KG_PER_WEEK[str(goal.pace)])
        required = rate * c.KCAL_PER_KG / 7

    caps = {
        LimitingRule.MAX_DEFICIT_PCT_TDEE: c.MAX_DEFICIT_FRACTION_OF_TDEE * tdee_value,
        LimitingRule.MAX_DEFICIT_KCAL: c.MAX_DEFICIT_KCAL,
        LimitingRule.MAX_WEEKLY_LOSS_PCT:
            person.weight_kg * c.MAX_WEEKLY_LOSS_FRACTION * c.KCAL_PER_KG / 7,
        LimitingRule.CALORIE_FLOOR: tdee_value - floor,
    }
    rule, cap = min(caps.items(), key=lambda kv: kv[1])
    calcs.update(required_deficit=required, total_deficit=total,
                 deficit_caps={str(k): v for k, v in caps.items()},
                 daily_offset_formula=f"deficit = ({person.weight_kg} - {goal.target_weight_kg})"
                 f" kg x {c.KCAL_PER_KG:.0f} / days, capped by hard limits")

    if cap <= 0:
        warning = ("Your daily energy use is at or below the safe minimum intake, so diet "
                   "alone can't create a safe deficit. More daily activity is the safe route.")
        return _Offset(0.0, None, LimitingRule.CALORIE_FLOOR, False, (warning,))
    if required > cap:
        return _Offset(-cap, _days_needed(total, cap), rule, True,
                       (f"Deadline extended to stay within the {rule} limit.",))
    days = goal.deadline_days if goal.deadline_days is not None else _days_needed(total,
                                                                                  required)
    return _Offset(-required, days, None, True, ())


def _gain_offset(person: Person, goal: Goal, calcs: dict[str, object]) -> _Offset:
    assert goal.target_weight_kg is not None
    total = (goal.target_weight_kg - person.weight_kg) * c.KCAL_PER_KG
    if goal.deadline_days is not None:
        required = total / goal.deadline_days
    else:
        required = c.GAIN_PACE_SURPLUS_KCAL[str(goal.pace)]
    caps = {
        LimitingRule.MAX_SURPLUS_KCAL: c.GAIN_MAX_SURPLUS_KCAL,
        LimitingRule.MAX_WEEKLY_GAIN_PCT:
            person.weight_kg * c.GAIN_MAX_WEEKLY_FRACTION * c.KCAL_PER_KG / 7,
    }
    rule, cap = min(caps.items(), key=lambda kv: kv[1])
    calcs.update(required_surplus=required, total_surplus=total,
                 surplus_caps={str(k): v for k, v in caps.items()},
                 daily_offset_formula=f"surplus = ({goal.target_weight_kg} - "
                 f"{person.weight_kg}) kg x {c.KCAL_PER_KG:.0f} / days, capped")
    if required > cap:
        return _Offset(cap, _days_needed(total, cap), rule, True,
                       (f"Deadline extended to stay within the {rule} limit.",))
    days = goal.deadline_days if goal.deadline_days is not None else _days_needed(total,
                                                                                  required)
    return _Offset(required, days, None, True, ())


def _protein(person: Person, goal: Goal) -> tuple[int, tuple[int, int]]:
    """E4: g/kg of current weight, or of target weight during loss when BMI is obese."""
    ref = person.weight_kg
    obese = bmi_category(bmi(person.weight_kg, person.height_cm)) is BmiCategory.OBESE
    if goal.type is GoalType.LOSE and obese and goal.target_weight_kg is not None:
        ref = goal.target_weight_kg
    low, high = c.PROTEIN_G_PER_KG[str(goal.type)]
    return round_half_up(ref * low), (round_half_up(ref * low), round_half_up(ref * high))


def _water_ml(weight_kg: float) -> int:
    ml = weight_kg * c.WATER_ML_PER_KG
    glasses = round_half_up(ml / c.WATER_ROUND_ML) * c.WATER_ROUND_ML
    return int(min(c.WATER_MAX_ML, max(c.WATER_MIN_ML, glasses)))


def _inputs(person: Person, goal: Goal, health: HealthScreen) -> dict[str, object]:
    return {
        "age": person.age,
        "gender": str(person.gender),
        "height_cm": person.height_cm,
        "weight_kg": person.weight_kg,
        "activity": str(person.activity),
        "activity_unsure": person.activity_unsure,
        "goal_type": str(goal.type),
        "target_weight_kg": goal.target_weight_kg,
        "deadline_days": goal.deadline_days,
        "pace": str(goal.pace) if goal.pace else None,
        "health_flags": sorted(
            [k for k in ("pregnant", "breastfeeding", "weight_affecting_medication",
                         "disordered_eating_signs") if getattr(health, k)]
            + [f"condition:{x}" for x in health.conditions]
        ),
    }
