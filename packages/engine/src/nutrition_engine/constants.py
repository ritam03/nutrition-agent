"""Every rule-of-thumb number the engine uses, in one place.

Values marked PROVISIONAL are reasonable defaults awaiting the one-time dietitian review
(see docs/decisions.md). Change them here only, and bump FORMULA_VERSION when you do.
"""

from types import MappingProxyType

# Bump on any change to a formula or constant so stored plans stay auditable (E13).
FORMULA_VERSION = "engine-0.1.0"

KCAL_PER_KG = 7700.0  # 1 kg body fat ~ 7,700 kcal (engine doc, section 4)

# --- Form limits (PRD F1.1) ---
MIN_AGE, MAX_AGE = 18, 80
MIN_HEIGHT_CM, MAX_HEIGHT_CM = 120.0, 220.0
MIN_WEIGHT_KG, MAX_WEIGHT_KG = 30.0, 250.0

# --- E1: activity multipliers (engine doc, section 3) ---
ACTIVITY_MULTIPLIERS = MappingProxyType(
    {
        "sedentary": 1.2,
        "light": 1.375,
        "moderate": 1.55,
        "very": 1.725,
        "extra": 1.9,
    }
)

# --- E2: hard safety limits (never bypass) ---
CALORIE_FLOOR_FEMALE = 1200
CALORIE_FLOOR_MALE = 1500
# PROVISIONAL: "Other" uses the higher (more cautious) floor.
CALORIE_FLOOR_OTHER = 1500
MAX_WEEKLY_LOSS_FRACTION = 0.01  # 1% of body weight per week
MAX_DEFICIT_FRACTION_OF_TDEE = 0.25
MAX_DEFICIT_KCAL = 1000.0

# --- E3: BMI bands for Asian Indians ---
BMI_UNDERWEIGHT_BELOW = 18.0
BMI_NORMAL_MAX = 22.9  # top of normal, used for suggested and maximum gain targets
BMI_OVERWEIGHT_FROM = 23.0
BMI_OBESE_FROM = 25.0
BMI_REFERRAL_AT = 35.0  # confirmed by product owner, 2026-12-12; dietitian to review

# --- Pace options for loss, kg/week (engine doc 1c). MAX = 1% of body weight. ---
LOSS_PACE_KG_PER_WEEK = MappingProxyType({"slow": 0.25, "moderate": 0.5, "fast": 0.75})

# --- E5: weight gain ---
GAIN_MAX_SURPLUS_KCAL = 500.0
GAIN_MAX_WEEKLY_FRACTION = 0.005  # 0.5% of body weight per week
GAIN_PACE_SURPLUS_KCAL = MappingProxyType(
    {"slow": 250.0, "moderate": 375.0, "fast": 500.0, "max": 500.0}
)

# --- E4: macros. PROVISIONAL apart from the PRD's 1.2-1.5 g/kg protein range for loss. ---
PROTEIN_G_PER_KG = MappingProxyType(
    {"lose": (1.2, 1.5), "gain": (1.2, 1.6), "maintain": (1.0, 1.2)}
)
FAT_FRACTION_OF_KCAL = 0.25  # PROVISIONAL, within the 20-30% band
FIBRE_G_PER_1000_KCAL = 15.0  # PROVISIONAL
FIBRE_MIN_G = 25.0  # PROVISIONAL
WATER_ML_PER_KG = 35.0  # PROVISIONAL
WATER_MIN_ML, WATER_MAX_ML = 2000, 4000  # PROVISIONAL
WATER_ROUND_ML = 250  # one glass

# --- E6: weekly budget ---
REBALANCE_MIN_DAYS, REBALANCE_MAX_DAYS = 2, 3

# --- E7: trend weight (EMA smoothing per day) ---
TREND_ALPHA_PER_DAY = 0.1

# --- E8: adaptive TDEE ---
ADAPTIVE_MIN_DAYS = 21  # "from about week 3"
LOG_STATUS_WEIGHT = MappingProxyType({"logged": 1.0, "partial": 0.5, "assumed": 0.25})
ADAPTIVE_CLAMP_FRACTION = 0.25  # blended TDEE stays within +/-25% of the formula

# --- E9: recalculation ---
RECALC_EVERY_DAYS = 28
RECALC_WEIGHT_CHANGE_KG = 2.0
PLATEAU_DAYS = 21
PLATEAU_MAX_CHANGE_KG = 0.2  # PROVISIONAL: "flat" = trend moved less than this in 3 weeks

# --- E10: maintenance step-up ---
STEP_UP_MIN_WEEKS, STEP_UP_MAX_WEEKS = 2, 4
