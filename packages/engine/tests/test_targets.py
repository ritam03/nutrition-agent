"""E2 goal safety, E4 macros, E5 gain/maintain, E13 audit. Persona numbers from the engine doc."""

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from nutrition_engine import (
    FORMULA_VERSION,
    ActivityLevel,
    Gender,
    Goal,
    GoalType,
    HealthScreen,
    LimitingRule,
    Pace,
    Person,
    Targets,
    UnsafeTargetWeight,
    calorie_floor,
    compute_targets,
    tdee,
)


def targets_for(person: Person, goal: Goal) -> Targets:
    result = compute_targets(person, goal, HealthScreen())
    assert result.targets is not None
    return result.targets


# --- Persona from docs/calorie-engine.md -------------------------------------------------

def test_persona_loss_targets_match_doc(persona: Person) -> None:
    t = targets_for(persona, Goal(GoalType.LOSE, target_weight_kg=80, deadline_days=168))
    assert t.bmr == 1893
    assert t.tdee == 2602
    assert t.daily_offset_kcal == -458
    assert t.kcal_per_day == 2144
    assert t.weekly_kcal == 15007
    assert t.expected_weekly_change_kg == pytest.approx(-0.42, abs=0.005)
    assert t.deadline_days == 168
    assert not t.deadline_extended
    assert t.limiting_rule is None


def test_persona_audit_carries_inputs_and_version(persona: Person) -> None:
    t = targets_for(persona, Goal(GoalType.LOSE, target_weight_kg=80, deadline_days=168))
    assert t.audit.formula_version == FORMULA_VERSION
    assert t.audit.inputs["weight_kg"] == 90
    assert t.audit.inputs["goal_type"] == "lose"
    assert t.audit.calculations["bmr"] == pytest.approx(1892.5)
    assert "deficit" in t.audit.calculations["daily_offset_formula"]


# --- E2: unsafe goals extend the deadline, never deepen the deficit ----------------------

def test_too_fast_goal_extends_deadline_at_25_percent_cap(persona: Person) -> None:
    t = targets_for(persona, Goal(GoalType.LOSE, target_weight_kg=80, deadline_days=56))
    # caps: 25% TDEE = 650.5, 1000, 1%/wk = 990, floor gap = 1102 -> 25% binds
    assert t.limiting_rule is LimitingRule.MAX_DEFICIT_PCT_TDEE
    assert t.deadline_extended
    assert t.requested_deadline_days == 56
    assert t.deadline_days == 119  # ceil(77000 / 650.55)
    assert t.kcal_per_day == 1952


def test_floor_binds_for_small_sedentary_woman() -> None:
    p = Person(age=40, gender=Gender.FEMALE, height_cm=160, weight_kg=60,
               activity=ActivityLevel.SEDENTARY)
    t = targets_for(p, Goal(GoalType.LOSE, target_weight_kg=55, deadline_days=56))
    assert t.kcal_per_day == 1200
    assert t.limiting_rule is LimitingRule.CALORIE_FLOOR
    assert t.deadline_extended


def test_one_percent_rule_binds_for_light_heavy_active_man() -> None:
    # Very active, so 25% of TDEE > 1%/wk rate cap; 1000 kcal abs cap also > rate cap.
    p = Person(age=25, gender=Gender.MALE, height_cm=175, weight_kg=60,
               activity=ActivityLevel.EXTRA)
    t = targets_for(p, Goal(GoalType.LOSE, target_weight_kg=58, deadline_days=7))
    assert t.limiting_rule is LimitingRule.MAX_WEEKLY_LOSS_PCT
    assert t.expected_weekly_change_kg == pytest.approx(-0.6, abs=0.01)


def test_absolute_1000_kcal_cap_binds_for_large_active_man() -> None:
    p = Person(age=25, gender=Gender.MALE, height_cm=200, weight_kg=138,
               activity=ActivityLevel.EXTRA)  # BMI 34.5, just under the referral line
    t = targets_for(p, Goal(GoalType.LOSE, target_weight_kg=120, deadline_days=7))
    assert t.limiting_rule is LimitingRule.MAX_DEFICIT_KCAL
    assert t.daily_offset_kcal == -1000


def test_tdee_below_floor_means_no_safe_diet_deficit() -> None:
    p = Person(age=75, gender=Gender.FEMALE, height_cm=145, weight_kg=45,
               activity=ActivityLevel.SEDENTARY)
    assert tdee(p) < 1200
    # BMI 21.4: allowed to try for a small loss, but diet alone can't do it safely.
    t = targets_for(p, Goal(GoalType.LOSE, target_weight_kg=44, deadline_days=56))
    assert t.kcal_per_day == 1200
    assert not t.goal_achievable
    assert t.deadline_days is None
    assert t.warnings


def test_pace_without_deadline(persona: Person) -> None:
    t = targets_for(persona, Goal(GoalType.LOSE, target_weight_kg=80, pace=Pace.MODERATE))
    assert t.daily_offset_kcal == -550  # 0.5 kg/wk * 7700 / 7
    assert t.deadline_days == 140


def test_max_pace_is_one_percent_of_body_weight(persona: Person) -> None:
    t = targets_for(persona, Goal(GoalType.LOSE, target_weight_kg=80, pace=Pace.MAX))
    # 1% of 90 kg = 0.9 kg/wk -> 990 kcal, but 25% TDEE (650.5) binds first.
    assert t.limiting_rule is LimitingRule.MAX_DEFICIT_PCT_TDEE


def test_loss_target_below_healthy_bmi_is_refused(persona: Person) -> None:
    with pytest.raises(UnsafeTargetWeight) as err:
        compute_targets(persona, Goal(GoalType.LOSE, target_weight_kg=55, deadline_days=365),
                        HealthScreen())
    assert err.value.limit_kg == pytest.approx(18.0 * 1.82**2, abs=0.1)


def test_loss_target_must_be_below_current(persona: Person) -> None:
    with pytest.raises(ValueError):
        compute_targets(persona, Goal(GoalType.LOSE, target_weight_kg=95, deadline_days=100),
                        HealthScreen())


def test_goal_requires_deadline_or_pace() -> None:
    with pytest.raises(ValueError):
        Goal(GoalType.LOSE, target_weight_kg=80)


def test_goal_deadline_must_be_positive() -> None:
    with pytest.raises(ValueError):
        Goal(GoalType.LOSE, target_weight_kg=80, deadline_days=0)


def test_gain_target_must_be_above_current(persona: Person) -> None:
    with pytest.raises(ValueError):
        compute_targets(persona, Goal(GoalType.GAIN, target_weight_kg=85, pace=Pace.SLOW),
                        HealthScreen())


def test_gain_by_pace() -> None:
    p = Person(age=22, gender=Gender.FEMALE, height_cm=165, weight_kg=50,
               activity=ActivityLevel.LIGHT)
    t = targets_for(p, Goal(GoalType.GAIN, target_weight_kg=53, pace=Pace.SLOW))
    # min(500, 0.5% of 50 kg/wk = 275) > 250, so the slow pace is used as is.
    assert t.daily_offset_kcal == 250
    assert t.deadline_days == 93  # ceil(3 * 7700 / 250)


def test_goal_requires_target_for_lose_and_gain() -> None:
    with pytest.raises(ValueError):
        Goal(GoalType.GAIN, deadline_days=30)


# --- E5: gain and maintenance ------------------------------------------------------------

def test_maintenance_target_equals_tdee(persona: Person) -> None:
    t = targets_for(persona, Goal(GoalType.MAINTAIN))
    assert t.kcal_per_day == 2602
    assert t.daily_offset_kcal == 0


def test_gain_surplus_capped_at_500() -> None:
    p = Person(age=22, gender=Gender.MALE, height_cm=178, weight_kg=60,
               activity=ActivityLevel.MODERATE)
    t = targets_for(p, Goal(GoalType.GAIN, target_weight_kg=66, deadline_days=28))
    assert 0 < t.daily_offset_kcal <= 500
    assert t.deadline_extended


def test_gain_within_range_keeps_deadline() -> None:
    p = Person(age=22, gender=Gender.MALE, height_cm=178, weight_kg=60,
               activity=ActivityLevel.MODERATE)
    t = targets_for(p, Goal(GoalType.GAIN, target_weight_kg=63, deadline_days=154))
    assert t.daily_offset_kcal == 150  # 3*7700/154; slower than 250 is allowed
    assert not t.deadline_extended


def test_gain_target_into_obese_band_is_refused() -> None:
    p = Person(age=22, gender=Gender.MALE, height_cm=170, weight_kg=65,
               activity=ActivityLevel.LIGHT)
    with pytest.raises(UnsafeTargetWeight):
        compute_targets(p, Goal(GoalType.GAIN, target_weight_kg=75, pace=Pace.SLOW),
                        HealthScreen())


# --- E4: macros --------------------------------------------------------------------------

def test_protein_uses_target_weight_when_obese() -> None:
    p = Person(age=35, gender=Gender.FEMALE, height_cm=160, weight_kg=80,
               activity=ActivityLevel.LIGHT)  # BMI 31.25
    t = targets_for(p, Goal(GoalType.LOSE, target_weight_kg=65, pace=Pace.MODERATE))
    assert t.protein_g == round(65 * 1.2)
    assert t.protein_range_g == (round(65 * 1.2), round(65 * 1.5))


def test_protein_uses_current_weight_when_not_obese(persona: Person) -> None:
    # Persona BMI 27.2 is obese under Indian bands, so use a lighter person here.
    p = Person(age=30, gender=Gender.MALE, height_cm=175, weight_kg=74,
               activity=ActivityLevel.LIGHT)  # BMI 24.2
    t = targets_for(p, Goal(GoalType.LOSE, target_weight_kg=70, pace=Pace.SLOW))
    assert t.protein_g == round(74 * 1.2)


def test_macros_add_up_to_calories(persona: Person) -> None:
    t = targets_for(persona, Goal(GoalType.LOSE, target_weight_kg=80, deadline_days=168))
    total = t.protein_g * 4 + t.fat_g * 9 + t.carbs_g * 4
    assert total == pytest.approx(t.kcal_per_day, abs=10)
    assert t.fibre_g >= 25
    assert t.water_ml % 250 == 0


# --- Property tests: hard limits hold for every valid input ------------------------------

people = st.builds(
    Person,
    age=st.integers(18, 80),
    gender=st.sampled_from(list(Gender)),
    height_cm=st.floats(140, 210),
    weight_kg=st.floats(40, 180),
    activity=st.sampled_from(list(ActivityLevel)),
    activity_unsure=st.booleans(),
)


@settings(max_examples=400, deadline=None)
@given(person=people, loss_kg=st.floats(0.5, 40), days=st.integers(7, 730))
def test_loss_never_breaks_a_hard_limit(person: Person, loss_kg: float, days: int) -> None:
    target = person.weight_kg - loss_kg
    try:
        result = compute_targets(person, Goal(GoalType.LOSE, target_weight_kg=target,
                                              deadline_days=days), HealthScreen())
    except UnsafeTargetWeight:
        return
    t = result.targets
    if t is None:  # screening refused (e.g. BMI >= 35 or underweight)
        return
    deficit = -t.daily_offset_kcal
    assert t.kcal_per_day >= calorie_floor(person.gender)
    assert deficit <= 0.25 * tdee(person) + 1
    assert deficit <= 1000
    assert -t.expected_weekly_change_kg <= 0.01 * person.weight_kg + 0.005


@settings(max_examples=200, deadline=None)
@given(person=people, gain_kg=st.floats(0.5, 15), days=st.integers(7, 730))
def test_gain_surplus_never_exceeds_500(person: Person, gain_kg: float, days: int) -> None:
    try:
        result = compute_targets(person, Goal(GoalType.GAIN, target_weight_kg=person.weight_kg
                                              + gain_kg, deadline_days=days), HealthScreen())
    except UnsafeTargetWeight:
        return
    t = result.targets
    if t is not None:
        floor = calorie_floor(person.gender)
        assert t.kcal_per_day >= floor
        # The surplus stays <= 500 unless the calorie floor itself lifts intake.
        assert 0 <= t.daily_offset_kcal <= 500 or t.kcal_per_day == floor
