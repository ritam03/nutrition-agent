# Decisions log

Product decisions confirmed by the owner, and provisional values awaiting confirmation or the one-time dietitian review. Engine constants live in `packages/engine/src/nutrition_engine/constants.py`.

## Confirmed (2026-12-12)

| Decision | Choice | Notes |
| --- | --- | --- |
| Approach | MVP first, free tiers only; upgrade later | |
| Repository | github.com/ritam03/nutrition-agent, public | No secrets or user data in Git |
| LLM | Google Gemini Flash (free tier) | Behind a provider-agnostic wrapper. Free tier may use prompts for training: send only what each call needs, never name or contacts |
| Hosting | Supabase (Postgres + Auth), Vercel (web), Render (API), Upstash (Redis) | Render free tier sleeps after 15 min idle (~30 s cold start) |
| BMI referral threshold | BMI >= 35: refer before any deficit; maintenance plan still allowed | Matches the engine doc; provisional until dietitian review |
| Engine spec | docs/calorie-engine.md, from the owner's Google Doc | The PRD's Asian Indian BMI bands (E3) override the doc's WHO bands |

## Provisional: needs owner or dietitian confirmation

| Item | Current value | Why |
| --- | --- | --- |
| Underweight and weight loss | BMI < 18.0 cannot set a loss goal; gain or maintain only | Safety default |
| Loss target limit | Target weight must keep BMI >= 18.0 | Safety default |
| Gain target limit | Target weight must keep BMI <= 22.9 (top of normal) | Avoid gaining into overweight |
| Gain pace | Surplus <= 500 kcal/day and <= 0.5% body weight/week; paces slow 250 / moderate 375 / fast 500 kcal | Engine doc: 250-500 kcal, 0.25-0.5%/week |
| Calorie floor for gender "Other" | 1,500 kcal (the higher floor) | More cautious |
| Protein | Loss 1.2 g/kg (range 1.2-1.5, on target weight if BMI >= 25); gain 1.2 (1.2-1.6); maintain 1.0 (1.0-1.2) | PRD gives the loss range only |
| Fat | 25% of kcal | Within the 20-30% band |
| Fibre | 15 g per 1,000 kcal, minimum 25 g | Awaiting ICMR-NIN confirmation by dietitian |
| Water | 35 ml/kg, rounded to 250 ml glasses, 2-4 L | |
| Plateau | Trend moved < 0.2 kg in 21 days | PRD says "flat trend for 3 weeks" |
| Adaptive TDEE weighting | Logged day 1.0, partly logged 0.5, assumed 0.25; result kept within +/-25% of formula | |
| Weight change recalculation | Every 2.0 kg (PRD: 2-3 kg) | |
| Exercise (engine doc Plan B) | Not in the MVP; targets are diet-only (Plan A) | PRD open question on exercise |
