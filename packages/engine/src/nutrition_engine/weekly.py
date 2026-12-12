"""E6 weekly budget, E7 trend weight, E8 adaptive TDEE, E9 recalculation, E10 step-up."""

from collections.abc import Sequence
from datetime import date

from . import constants as c
from .models import (
    AdaptiveTdee,
    DayLog,
    GoalType,
    Rebalance,
    RecalcReason,
    TrendPoint,
)
from .targets import round_half_up


def weekly_budget(daily_kcal: int) -> int:
    return daily_kcal * 7


def rebalance_after_overage(daily_target: int, floor: int, overage_kcal: float,
                            spread_days: int = 3) -> Rebalance:
    """E6: spread a heavy day over the next 2-3 days, never below the floor.

    Eating under target is never "paid back" with extra food, and whatever can't be
    recovered within the floor is simply reported, not pushed further.
    """
    if not c.REBALANCE_MIN_DAYS <= spread_days <= c.REBALANCE_MAX_DAYS:
        raise ValueError("spread_days must be 2 or 3")
    if overage_kcal <= 0:
        return Rebalance((daily_target,) * spread_days, 0)
    per_day = min(overage_kcal / spread_days, max(0, daily_target - floor))
    adjusted = tuple(round_half_up(daily_target - per_day) for _ in range(spread_days))
    unrecovered = round_half_up(overage_kcal - per_day * spread_days)
    return Rebalance(adjusted, unrecovered)


def trend_weights(weigh_ins: Sequence[tuple[date, float]],
                  alpha: float = c.TREND_ALPHA_PER_DAY) -> list[TrendPoint]:
    """E7: exponential moving average, adjusted for the number of days between weigh-ins."""
    points: list[TrendPoint] = []
    for day, weight in weigh_ins:
        if not points:
            points.append(TrendPoint(day, weight, weight))
            continue
        prev = points[-1]
        gap = (day - prev.day).days
        if gap <= 0:
            raise ValueError("weigh-ins must be in strictly increasing date order")
        a = 1 - (1 - alpha) ** gap
        points.append(TrendPoint(day, weight, prev.trend_kg + a * (weight - prev.trend_kg)))
    return points


def adaptive_tdee(formula_tdee: float, logs: Sequence[DayLog], trend_start_kg: float,
                  trend_end_kg: float) -> AdaptiveTdee:
    """E8: blend observed TDEE with the formula, weighted by how complete the logs are.

    observed = average intake - (trend change x 7700 / days). Losing weight (negative
    change) means the body burned more than was eaten, so observed TDEE > intake.
    """
    days = len(logs)
    if days < c.ADAPTIVE_MIN_DAYS:
        return AdaptiveTdee(formula_tdee, formula_tdee, None, 0.0, False)
    avg_intake = sum(d.intake_kcal for d in logs) / days
    observed = avg_intake - (trend_end_kg - trend_start_kg) * c.KCAL_PER_KG / days
    weight = sum(c.LOG_STATUS_WEIGHT[str(d.status)] for d in logs) / days
    blended = weight * observed + (1 - weight) * formula_tdee
    low = formula_tdee * (1 - c.ADAPTIVE_CLAMP_FRACTION)
    high = formula_tdee * (1 + c.ADAPTIVE_CLAMP_FRACTION)
    return AdaptiveTdee(min(high, max(low, blended)), formula_tdee, observed, weight, True)


def recalculation_due(today: date, last_calc_date: date, weight_at_last_calc: float,
                      current_trend_kg: float, trend_21_days_ago: float | None,
                      goal_type: GoalType) -> tuple[RecalcReason, ...]:
    """E9: every 4 weeks, every 2+ kg change, or a 3-week plateau while losing or gaining."""
    reasons: list[RecalcReason] = []
    if (today - last_calc_date).days >= c.RECALC_EVERY_DAYS:
        reasons.append(RecalcReason.SCHEDULED)
    if abs(current_trend_kg - weight_at_last_calc) >= c.RECALC_WEIGHT_CHANGE_KG:
        reasons.append(RecalcReason.WEIGHT_CHANGE)
    if (goal_type is not GoalType.MAINTAIN and trend_21_days_ago is not None
            and abs(current_trend_kg - trend_21_days_ago) < c.PLATEAU_MAX_CHANGE_KG):
        reasons.append(RecalcReason.PLATEAU)
    return tuple(reasons)


def maintenance_step_up(current_kcal: int, maintenance_kcal: int,
                        weeks: int = 3) -> tuple[int, ...]:
    """E10: after the goal, raise intake to maintenance in equal weekly steps."""
    if not c.STEP_UP_MIN_WEEKS <= weeks <= c.STEP_UP_MAX_WEEKS:
        raise ValueError("step-up must take 2 to 4 weeks")
    step = (maintenance_kcal - current_kcal) / weeks
    return tuple(round_half_up(current_kcal + step * i) for i in range(1, weeks + 1))
