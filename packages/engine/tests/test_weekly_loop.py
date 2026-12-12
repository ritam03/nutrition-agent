"""E6 weekly budget, E7 trend weight, E8 adaptive TDEE, E9 recalculation, E10 maintenance."""

from datetime import date, timedelta

import pytest
from nutrition_engine import (
    DayLog,
    GoalType,
    LogStatus,
    RecalcReason,
    adaptive_tdee,
    maintenance_step_up,
    rebalance_after_overage,
    recalculation_due,
    trend_weights,
    weekly_budget,
)

D0 = date(2026, 1, 1)


# --- E6 ----------------------------------------------------------------------------------

def test_weekly_budget() -> None:
    assert weekly_budget(2144) == 15008


def test_overage_spread_over_three_days() -> None:
    r = rebalance_after_overage(daily_target=2000, floor=1500, overage_kcal=900)
    assert r.adjusted_targets == (1700, 1700, 1700)
    assert r.unrecovered_kcal == 0


def test_overage_never_pushes_below_floor() -> None:
    r = rebalance_after_overage(daily_target=2000, floor=1500, overage_kcal=2000)
    assert r.adjusted_targets == (1500, 1500, 1500)
    assert r.unrecovered_kcal == 500


def test_overage_over_two_days() -> None:
    r = rebalance_after_overage(daily_target=2000, floor=1200, overage_kcal=300, spread_days=2)
    assert r.adjusted_targets == (1850, 1850)


def test_no_overage_means_no_change() -> None:
    r = rebalance_after_overage(daily_target=2000, floor=1500, overage_kcal=-400)
    assert r.adjusted_targets == (2000, 2000, 2000)


@pytest.mark.parametrize("days", [1, 4])
def test_spread_must_be_two_or_three_days(days: int) -> None:
    with pytest.raises(ValueError):
        rebalance_after_overage(daily_target=2000, floor=1500, overage_kcal=100,
                                spread_days=days)


# --- E7 ----------------------------------------------------------------------------------

def test_trend_starts_at_first_weight_and_smooths() -> None:
    pts = trend_weights([(D0, 90.0), (D0 + timedelta(days=1), 89.0)])
    assert pts[0].trend_kg == 90.0
    assert pts[1].trend_kg == pytest.approx(89.9)


def test_trend_handles_gaps_between_weigh_ins() -> None:
    pts = trend_weights([(D0, 90.0), (D0 + timedelta(days=2), 89.0)])
    assert pts[1].trend_kg == pytest.approx(90 - 0.19)


def test_trend_requires_increasing_dates() -> None:
    with pytest.raises(ValueError):
        trend_weights([(D0, 90.0), (D0, 89.0)])


def test_trend_empty() -> None:
    assert trend_weights([]) == []


# --- E8 ----------------------------------------------------------------------------------

def logs(n: int, kcal: float, status: LogStatus) -> list[DayLog]:
    return [DayLog(D0 + timedelta(days=i), kcal, status) for i in range(n)]


def test_adaptive_tdee_not_used_before_three_weeks() -> None:
    r = adaptive_tdee(2400, logs(20, 2000, LogStatus.LOGGED), 80.0, 79.0)
    assert r.value == 2400
    assert not r.used_observed


def test_adaptive_tdee_full_logging_uses_observed() -> None:
    r = adaptive_tdee(2400, logs(28, 2000, LogStatus.LOGGED), 80.0, 79.0)
    assert r.observed == pytest.approx(2000 + 7700 / 28)
    assert r.value == pytest.approx(r.observed)
    assert r.used_observed


def test_adaptive_tdee_weighted_by_completeness() -> None:
    r = adaptive_tdee(2400, logs(28, 2000, LogStatus.ASSUMED), 80.0, 79.0)
    assert r.weight == pytest.approx(0.25)
    assert r.value == pytest.approx(0.25 * (2000 + 7700 / 28) + 0.75 * 2400)


def test_adaptive_tdee_clamped_to_25_percent_of_formula() -> None:
    # Implausible: eating 1000 kcal and gaining 2 kg -> observed far below formula.
    r = adaptive_tdee(2400, logs(28, 1000, LogStatus.LOGGED), 80.0, 82.0)
    assert r.value == pytest.approx(2400 * 0.75)


# --- E9 ----------------------------------------------------------------------------------

def test_recalc_after_four_weeks() -> None:
    reasons = recalculation_due(today=D0 + timedelta(days=28), last_calc_date=D0,
                                weight_at_last_calc=90, current_trend_kg=89.5,
                                trend_21_days_ago=None, goal_type=GoalType.LOSE)
    assert reasons == (RecalcReason.SCHEDULED,)


def test_recalc_after_2kg_change() -> None:
    reasons = recalculation_due(today=D0 + timedelta(days=10), last_calc_date=D0,
                                weight_at_last_calc=90, current_trend_kg=88,
                                trend_21_days_ago=None, goal_type=GoalType.LOSE)
    assert RecalcReason.WEIGHT_CHANGE in reasons


def test_recalc_on_plateau() -> None:
    reasons = recalculation_due(today=D0 + timedelta(days=21), last_calc_date=D0,
                                weight_at_last_calc=90, current_trend_kg=89.9,
                                trend_21_days_ago=90.0, goal_type=GoalType.LOSE)
    assert reasons == (RecalcReason.PLATEAU,)


def test_no_plateau_check_for_maintenance() -> None:
    reasons = recalculation_due(today=D0 + timedelta(days=21), last_calc_date=D0,
                                weight_at_last_calc=70, current_trend_kg=70,
                                trend_21_days_ago=70, goal_type=GoalType.MAINTAIN)
    assert reasons == ()


# --- E10 ---------------------------------------------------------------------------------

def test_maintenance_step_up_over_three_weeks() -> None:
    assert maintenance_step_up(1800, 2400, weeks=3) == (2000, 2200, 2400)


@pytest.mark.parametrize("weeks", [1, 5])
def test_step_up_weeks_must_be_2_to_4(weeks: int) -> None:
    with pytest.raises(ValueError):
        maintenance_step_up(1800, 2400, weeks=weeks)
