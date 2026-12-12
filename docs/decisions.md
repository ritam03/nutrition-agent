# Decisions log

Product decisions confirmed by the owner, and values still awaiting the one-time dietitian review. Engine constants live in `packages/engine/src/nutrition_engine/constants.py`; food data rules live in `packages/fooddb/src/nutrition_fooddb/` (`data/` and `quality.py`).

## Confirmed by the owner

| Date | Decision | Choice | Notes |
| --- | --- | --- | --- |
| 2026-12-12 | Approach | MVP first, free tiers only; upgrade later | |
| 2026-12-12 | Repository | github.com/ritam03/nutrition-agent, public | No secrets or user data in Git |
| 2026-12-12 | LLM | Google Gemini Flash (free tier) | Behind a provider-agnostic wrapper. Free tier may use prompts for training: send only what each call needs, never name or contacts |
| 2026-12-12 | Hosting | Supabase (Postgres + Auth), Vercel (web), Render (API), Upstash (Redis) | Render free tier sleeps after 15 min idle (~30 s cold start) |
| 2026-12-12 | BMI referral threshold | BMI >= 35: refer before any deficit; maintenance plan still allowed | Matches the engine doc |
| 2026-12-12 | Engine spec | docs/calorie-engine.md, from the owner's Google Doc | The PRD's Asian Indian BMI bands (E3) override the doc's WHO bands |
| 2026-12-12 | Engine defaults (M1) | All values in the "Engine defaults" table below | Owner: "defaults look fine" |
| 2026-12-12 | Basic foods source | USDA FoodData Central (public domain) for milk, eggs, fruit, grains, meat, oils | IFCT 2017 is not openly published; swap in later if NIN grants access |
| 2026-12-12 | INDB data quality | Automatic plausibility checks hide bad entries; a hand-reviewed core list covers everyday foods | |
| 2026-12-12 | Portions | Our own household-measure table, not INDB serving sizes | INDB "bowl" ranges from 55 g to 968 g |

### Engine defaults (confirmed 2026-12-12)

| Item | Value |
| --- | --- |
| Underweight and weight loss | BMI < 18.0 cannot set a loss goal; gain or maintain only |
| Loss target limit | Target weight must keep BMI >= 18.0 |
| Gain target limit | Target weight must keep BMI <= 22.9 (top of normal) |
| Gain pace | Surplus <= 500 kcal/day and <= 0.5% body weight/week; paces slow 250 / moderate 375 / fast 500 kcal |
| Calorie floor for gender "Other" | 1,500 kcal (the higher floor) |
| Protein | Loss 1.2 g/kg (range 1.2-1.5, on target weight if BMI >= 25); gain 1.2 (1.2-1.6); maintain 1.0 (1.0-1.2) |
| Fat | 25% of kcal |
| Fibre | 15 g per 1,000 kcal, minimum 25 g |
| Water | 35 ml/kg, rounded to 250 ml glasses, 2-4 L |
| Plateau | Trend moved < 0.2 kg in 21 days |
| Adaptive TDEE weighting | Logged day 1.0, partly logged 0.5, assumed 0.25; result kept within +/-25% of formula |
| Weight change recalculation | Every 2.0 kg |
| Exercise (engine doc Plan B) | Not in the MVP; targets are diet-only (Plan A) |

## Food data (M2)

**Sources.** INDB recipes (1,014, downloaded at build time because the INDB repository has no licence file, so the data is not committed here), USDA SR Legacy plus one FNDDS item (committed snapshot of the ~65 foods we use, public domain), and 12 composites built from USDA ingredients.

**Quality checks** (`quality.py`). An INDB entry is hidden from search when:
- energy is above 550 kcal/100 g (INDB counts all frying oil as eaten: poori 738, pakoras ~675, medu vada 745), or
- energy differs from 4/4/9 kcal per g of protein/carbs/fat by more than 20% (or 25 kcal), or
- energy is missing, or protein + carbs + fat exceed 100 g per 100 g.

The current build hides 134 of 1,014 INDB entries.

**Core list** (`data/core_foods.csv`). 158 everyday foods with English, Hindi and Bengali aliases (Latin script and native script), a default unit, and the best source for each. A core food can never point at a flagged record: the build fails.

**Paneer** uses USDA FNDDS 2705740 for now, although its sugar value (23 g/100 g) is implausible. Confirmed by the owner on 2026-12-12; revisit when a better source is found.

## Database, API and auth (M3)

- **Login: email OTP only** (Supabase Auth), confirmed 2026-12-12. No phone OTP: SMS is not on a free tier.
- The API checks Supabase tokens itself: with the project's public keys (`SUPABASE_URL`) in production, or the HS256 secret locally.
- Every table has row-level security switched on with no policies, so Supabase's public REST API cannot read it. Only the API (which owns the database connection) reads and writes data.
- Deleting a user deletes all their data (cascade). `GET /v1/me/export` returns everything we hold.
- A log item stores a copy of its nutrients at the moment it was logged, so a later food-database fix does not rewrite history.
- "Today" is the date in India (Asia/Kolkata). Logs can be added or edited for the last 7 days.
- Users under 18 are refused at sign-up and nothing is stored.
- Locally Postgres runs on host port 15432 (5432 is often taken by a local install).

## Onboarding interview (M4)

- Text chat first (voice in M7). One Gemini call per user message returns both the reply and the facts the user gave, to stay inside the free tier (about 10 calls a minute and a few hundred a day). The greeting is fixed text, so it needs no call.
- The model only writes words and records facts the user said. Code matches foods and computes grams, decides when the interview is complete, and runs the engine's safety screen after every turn.
- Goal, usual day and health cannot be skipped. Other topics can be marked "prefer not to say". "Answered" is checked against the data: a weight-loss goal needs a target and a date or pace; women are asked about pregnancy and breastfeeding; a named medicine needs to be classified.
- A referral (medical condition, weight-affecting medicine, pregnancy) ends the interview early with a kind explanation. A BMI of 35 or more lets the interview continue, but no weight loss is promised.
- Replies that contain calorie or nutrient numbers are regenerated once; if they still contain numbers, those sentences are removed.
- The user reviews the extracted usual day (they can edit amounts and remove items) before it is saved; foods not in the database are kept for the plan step to estimate.
- Exit check: `uv run interview-eval` runs 10 personas (English, Hinglish, Bengali; referrals; Jain, vegan, hostel; a self-correction) against Gemini, with a cheaper Gemini model playing each user.
- Local development can sign in without Supabase (`DEV_AUTH=true`); the API refuses this whenever `SUPABASE_URL` is set.

## Awaiting the dietitian review (provisional)

| Item | Current value | Why |
| --- | --- | --- |
| Portion sizes (`data/portions.csv`) | katori 150 g (dry sabzi 120, cooked rice 130), glass 250 ml, tea cup 150 ml, medium roti 40 g, idli 40 g, plate of rice 250 g, etc. | Standard household measures |
| "Bowl" | Treated as a katori (150 g) | Most users mean a katori-sized bowl |
| Composite recipes (`data/composites.json`) | Poori, luchi, bhatura, samosa, pakora, medu vada, dosa (oil absorbed, not all frying oil); chai and coffee (about 2 tsp sugar per cup); sweet lassi; mishti doi | INDB values for these are implausible or missing |
| Paneer | USDA FNDDS "Cheese, paneer": 299 kcal, 15.9 g protein, but 22.5 g carbs and 23 g sugar per 100 g, which look wrong for paneer | No open alternative; needs an IFCT or dietitian value |
| Generic "dal" | INDB mixed dal, 62 kcal/100 g (93 kcal per katori) | Default when the user doesn't name the dal |
| Chicken biryani | Mapped to INDB mutton biryani | INDB has no chicken biryani |
| Fish | USDA carp for rohu / katla | Closest freshwater fish in USDA |
| Jaggery | USDA brown sugar | Not in USDA |
| Energy-density threshold | 550 kcal/100 g | Real dishes, even ladoo (~500), stay below |
| Medicines in the interview | Any regular prescription medicine that can change weight or appetite (steroids, insulin, antidepressants, antipsychotics, thyroid medicine, anti-epileptics) is flagged and referred; when unsure, the agent flags it. Vitamins are not flagged | Cautious default until reviewed |
