"""Referral rules from the PRD's Safety section. These must never be bypassable."""

import pytest
from nutrition_engine import (
    ActivityLevel,
    Condition,
    Gender,
    Goal,
    GoalType,
    HealthScreen,
    Person,
    PlanDecision,
    ReferralReason,
    compute_targets,
    screen,
)


def make(age: int = 30, weight: float = 70, height: float = 170,
         gender: Gender = Gender.FEMALE) -> Person:
    return Person(age=age, gender=gender, height_cm=height, weight_kg=weight,
                  activity=ActivityLevel.LIGHT)


def test_healthy_adult_gets_full_plan() -> None:
    result = screen(make(), HealthScreen())
    assert result.decision is PlanDecision.FULL_PLAN
    assert result.reasons == ()
    assert result.allows(GoalType.LOSE)


def test_under_18_is_blocked() -> None:
    result = screen(make(age=17), HealthScreen())
    assert result.decision is PlanDecision.BLOCKED
    assert ReferralReason.UNDER_18 in result.reasons
    assert not any(result.allows(g) for g in GoalType)


def test_over_80_is_blocked() -> None:
    result = screen(make(age=81), HealthScreen())
    assert result.decision is PlanDecision.BLOCKED
    assert ReferralReason.AGE_OUT_OF_RANGE in result.reasons


@pytest.mark.parametrize("health", [HealthScreen(pregnant=True),
                                    HealthScreen(breastfeeding=True)])
def test_pregnancy_and_breastfeeding_get_guidance_only(health: HealthScreen) -> None:
    result = screen(make(), health)
    assert result.decision is PlanDecision.GENERAL_GUIDANCE_ONLY
    assert not any(result.allows(g) for g in GoalType)


@pytest.mark.parametrize("condition", list(Condition))
def test_listed_conditions_get_referral_and_no_plan(condition: Condition) -> None:
    result = screen(make(), HealthScreen(conditions=frozenset({condition})))
    assert result.decision is PlanDecision.GENERAL_GUIDANCE_ONLY
    assert ReferralReason.MEDICAL_CONDITION in result.reasons


def test_weight_affecting_medication_gets_referral_and_no_plan() -> None:
    result = screen(make(), HealthScreen(weight_affecting_medication=True))
    assert result.decision is PlanDecision.GENERAL_GUIDANCE_ONLY
    assert ReferralReason.MEDICATION in result.reasons


def test_bmi_35_or_more_blocks_deficit_but_allows_maintenance() -> None:
    # 101.2 kg at 170 cm -> BMI 35.0
    result = screen(make(weight=101.2), HealthScreen())
    assert result.decision is PlanDecision.NO_DEFICIT
    assert ReferralReason.HIGH_BMI in result.reasons
    assert not result.allows(GoalType.LOSE)
    assert result.allows(GoalType.MAINTAIN)


def test_bmi_just_below_35_is_full_plan() -> None:
    result = screen(make(weight=101.0), HealthScreen())
    assert result.decision is PlanDecision.FULL_PLAN


def test_underweight_cannot_lose_but_can_gain() -> None:
    result = screen(make(weight=50), HealthScreen())  # BMI 17.3
    assert result.decision is PlanDecision.NO_DEFICIT
    assert ReferralReason.UNDERWEIGHT in result.reasons
    assert result.allows(GoalType.GAIN)
    assert not result.allows(GoalType.LOSE)


def test_disordered_eating_stops_any_deficit() -> None:
    result = screen(make(), HealthScreen(disordered_eating_signs=True))
    assert result.decision is PlanDecision.NO_DEFICIT
    assert ReferralReason.DISORDERED_EATING in result.reasons
    assert not result.allows(GoalType.LOSE)


def test_most_restrictive_decision_wins() -> None:
    result = screen(make(age=17), HealthScreen(pregnant=True, disordered_eating_signs=True))
    assert result.decision is PlanDecision.BLOCKED
    assert set(result.reasons) >= {ReferralReason.UNDER_18, ReferralReason.PREGNANCY,
                                   ReferralReason.DISORDERED_EATING}


def test_compute_targets_refuses_disallowed_goal() -> None:
    result = compute_targets(make(weight=50), Goal(GoalType.LOSE, target_weight_kg=48,
                                                   deadline_days=70), HealthScreen())
    assert result.targets is None
    assert result.screening.decision is PlanDecision.NO_DEFICIT


def test_compute_targets_gives_no_numbers_for_guidance_only() -> None:
    result = compute_targets(make(), Goal(GoalType.MAINTAIN),
                             HealthScreen(conditions=frozenset({Condition.DIABETES})))
    assert result.targets is None
