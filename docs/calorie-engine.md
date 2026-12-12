TITLE: Calorie Deficit Model for Time-Bound Weight Loss

<!-- TAB: Tab 1 -->
# Calorie Deficit Model for Time-Bound Weight Loss
How to calculate the daily and weekly calories a user should eat (and burn) to reach a target weight by a fixed date. The flow follows the whiteboard: Inputs → Safety → BMR → TDEE → Calorie Offset → Calorie Outputs. Scope: weight loss. Weight gain and maintenance are covered in a note at the end.
## 0. Inputs (example persona)
| Input | Symbol | Value |
| Age | A | 30 years |
| Gender | - | Male |
| Height | H | 182 cm |
| Current weight | W | 90 kg |
| Target weight | - | 80 kg (user-given, or suggested from BMI) |
| Weight to lose | ΔW | 10 kg |
| Deadline | ΔT | 24 weeks = 168 days (user-given, or suggested from pace) |
| Lifestyle / activity level | - | Lightly active (desk job + light exercise 1 to 3 days/week) |

## 1. Safety & Boundary Evaluation
Checks that the goal is medically reasonable before any calorie math.
### a) BMI check (is the target weight sensible?)
BMI = W (kg) / H (m)²
- Current BMI = 90 / 1.82² = 27.2 (Overweight: 25.0 to 29.9)
- Target BMI = 80 / 1.82² = 24.2 (Normal: 18.5 to 24.9)
- Healthy weight range at 182 cm = 18.5 × 1.82² to 24.9 × 1.82² = 61.3 to 82.5 kg. So the minimum loss to reach a normal BMI is 7.5 kg; the 10 kg goal is valid.
### b) Rate check (is the deadline safe?)
Required weekly loss = ΔW / weeks = 10 / 24 = 0.42 kg/week
Max safe rate = 1% of body weight per week = 90 × 0.01 = 0.90 kg/week
Evaluation: 0.42 kg/week ≤ 0.90 kg/week → SAFE. If the required rate is above the max, the app should extend the deadline instead of increasing the deficit.
Basis: CDC and NHS recommend about 0.5 to 1 kg (1 to 2 lb) per week; 1% of body weight per week is a commonly used upper limit that scales with the user's size.
### c) Pace options (if the user has no deadline)
| Pace | Rate (kg/week) | Weeks to lose 10 kg |
| Slow | 0.25 | 40 |
| Moderate (recommended) | 0.50 | 20 |
| Fast | 0.75 | ~13 |
| Max (1% of body weight) | 0.90 | ~11 |

## 2. BMR: Basal Metabolic Rate
Calories the body burns at complete rest just to stay alive (breathing, heartbeat, digestion, brain activity, body temperature).
Mifflin-St Jeor equation (W in kg, H in cm, A in years):
BMR (men) = 10 × W + 6.25 × H − 5 × A + 5
BMR (women) = 10 × W + 6.25 × H − 5 × A − 161
Source: Mifflin et al., American Journal of Clinical Nutrition, 1990. The Academy of Nutrition and Dietetics (Frankenfield et al., 2005) found it the most accurate of the common equations for healthy and overweight adults, which is why it is the industry default.
Persona: BMR = 10 × 90 + 6.25 × 182 − 5 × 30 + 5 = 900 + 1,137.5 − 150 + 5 = 1,892.5 kcal/day (13,248 kcal/week)
## 3. TDEE: Total Daily Energy Expenditure
Total calories burned in a day: BMR plus all movement (work, walking, exercise) and digesting food.
TDEE = BMR × Activity Multiplier
| Activity level | Typical user | Multiplier | Persona TDEE (kcal/day) |
| Sedentary | Desk job or student, little or no exercise | 1.2 | 2,271 |
| Lightly active | Desk job + light exercise 1 to 3 days/week | 1.375 | 2,602 |
| Moderately active | Exercise 3 to 5 days/week, or on-feet job (teacher, retail) | 1.55 | 2,933 |
| Very active | Hard exercise 6 to 7 days/week, or physical job (delivery, construction) | 1.725 | 3,265 |
| Extra active | Athlete training twice a day, or heavy manual work + training | 1.9 | 3,596 |

Basis: these multipliers are the widely used Harris-Benedict / Katch-McArdle activity factors and line up with the Physical Activity Level (PAL) bands in the FAO/WHO/UNU Human Energy Requirements report (2004). They are estimates; users tend to overstate activity, so default to the lower level when unsure.
Persona (lightly active): TDEE = 1,892.5 × 1.375 = 2,602 kcal/day (18,215 kcal/week)
## 4. Exact Calorie Offset Required
The total calorie gap needed to lose ΔW, spread across the deadline.
1 kg of body fat ≈ 7,700 kcal
Total calorie delta = ΔW × 7,700
Daily deficit = Total delta / days
Weekly deficit = Total delta / weeks

Persona:
- Total calorie delta = 10 × 7,700 = 77,000 kcal
- Daily deficit = 77,000 / 168 = 458 kcal/day
- Weekly deficit = 77,000 / 24 = 3,208 kcal/week
- Deficit as % of TDEE = 458 / 2,602 = 17.6% (within the usual 10 to 25% range)
## 5. Calorie Outputs
### Target calories
Target intake = TDEE − Daily deficit = 2,602 − 458 = 2,144 kcal/day
Minimum intake check: 2,144 ≥ 1,500 kcal (men's floor) → OK. Floors: 1,200 kcal/day for women, 1,500 kcal/day for men (Harvard Health / NIH guidance). If the target falls below the floor, cap it at the floor and extend the deadline.
### How to reach the deficit: eat less vs burn more
| Plan | Eat (kcal/day) | Extra exercise burn (kcal/day) | Eat (kcal/week) |
| A. Diet only | 2,144 | 0 | 15,007 |
| B. Diet + exercise (recommended) | 2,302 (−300) | ~158 | 16,115 |


## Summary of Results (persona)
| Metric | Daily | Weekly |
| BMR | 1,893 kcal | 13,248 kcal |
| TDEE | 2,602 kcal | 18,215 kcal |
| Required deficit | 458 kcal | 3,208 kcal |
| Target intake, Plan A (diet only) | 2,144 kcal | 15,007 kcal |
| Target intake, Plan B (diet + exercise) | 2,302 kcal | 16,115 kcal |
| Extra exercise burn, Plan B | ~158 kcal | ~1,110 kcal |
| Expected weight loss | ~0.06 kg | 0.42 kg (~1.7 kg per 4 weeks) |
| Total over 24 weeks | 77,000 kcal deficit → 10 kg (90 → 80 kg) |  |


## Guardrails & Notes
- Recalculate every 4 weeks or every 2 to 3 kg lost. BMR and TDEE drop as weight drops, so a fixed intake slowly stops working.
- The 7,700 rule overestimates long-term loss. The body adapts (metabolic adaptation, water shifts), so progress usually slows after a few months (Hall et al., NIH body-weight model, 2011). Use the app's weekly weigh-ins to adjust.
- Hard limits for the app: intake never below 1,200 (women) / 1,500 (men) kcal; loss never above 1% of body weight per week; deficit never above ~25% of TDEE or ~1,000 kcal/day.
- Refer to a doctor for users who are pregnant, under 18, have diabetes, heart or kidney conditions, or a BMI of 35 or more.
- Weight gain: same flow with a surplus: Target intake = TDEE + (ΔW × 7,700 / days). Keep the surplus at about 250 to 500 kcal/day (about 0.25 to 0.5% of body weight per week) to limit fat gain.
- Maintenance: Target intake = TDEE.
