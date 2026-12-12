# Nutrition Agent: final PRD

Dec 12, 2026 · @Ritam

## Overview

The Nutrition Agent is an AI dietitian. One voice interview captures the user's food habits, and a personal diet plan built from their own meals is ready right after the call. It then supports them every day the way a human dietitian would: follow-ups, plan changes, coaching, education and easy food logging.

**Problem.** A good dietitian is expensive for most people and hard to reach between visits. Calorie apps are cheap, but they hand out generic plans and demand tedious logging, so most users quit within weeks.

**Solution.** Replicate the dietitian's full service in an app that is easier to use than a calorie tracker.

- **Interview, not forms:** the user talks for about 10 minutes, as they would in a first consultation.
- **Plan from their own plate:** the first plan adjusts what the user already eats instead of replacing it.
- **Always available:** voice or chat, any time, with weekly follow-up reviews.

**Target users.** Healthy adults (18+) in India who want to lose, gain or maintain weight on everyday home food. Users with medical conditions or relevant medications get general guidance and a referral, not a calorie plan.

**Scope of this PRD.** A web app (PWA) first. A phone app follows on the same backend once the web version meets its success metrics.

## Goals and non-goals

**Goals**

1. Deliver everything a human dietitian provides, from assessment to follow-up, with no extra effort for the user.
2. Produce a safe, personal diet plan within 2 minutes of the onboarding call ending.
3. Make daily logging take under 15 seconds, with deeper conversation available whenever the user wants it.
4. Keep every calorie and nutrient number traceable to the engine and food database, never to the LLM.
5. Help users reach their goal at a medically safe pace, and keep them there afterwards.

**Non-goals (this version)**

- Medical nutrition therapy for diabetes, kidney disease, PCOS and similar conditions. These users are referred.
- Diagnosing anything, or advising on medication doses or drug-food interactions beyond a referral.
- Supplements, injections or weight-loss drugs.
- Fully generated recipe content or a food delivery marketplace.
- Native phone app, until the web version meets its metrics.

## User journey

A new user goes from sign-up to a personal diet plan in about 15 minutes, with no waiting week.

&#91;embedded content: user journey · onboarding to maintenance\]

The weekly loop (daily use, review, revision) repeats until the goal is reached. Monthly reassessments and the week-1 self-correction run inside that loop.

## Dietitian feature parity

Every service a human dietitian gives a weight-management client has a matching feature. P0 ships in the web MVP, P1 in the next release, P2 later.

| What a dietitian does | How the Nutrition Agent does it | Feature | Priority |
| --- | --- | --- | --- |
| Takes measurements (height, weight, waist) | Basic form at sign-up; weight and waist updates later | F1 | P0 |
| Diet history: typical day, 24-hour recall, food frequency | AI voice interview, one call | F1 | P0 |
| Lifestyle and routine assessment | Covered in the interview: work, activity, sleep, meal times | F1 | P0 |
| Medical and medication screen | Interview questions + rule-based referral | F1, Safety | P0 |
| Sets a realistic goal and timeline | Calorie engine checks the goal, suggests a safe deadline | F2 | P0 |
| Writes a personal diet chart | Meal-by-meal plan built from the user's own foods, with portions | F2 | P0 |
| Gives food exchange lists | 2 to 3 swappable options per meal slot | F2 | P0 |
| Monitors food intake | Quick logging by tap, voice or chat | F3 | P0 |
| Follow-up sessions | Weekly voice or chat review; monthly reassessment | F4 | P0 |
| Revises the plan | Plan changes from weight trend and logs, explained to the user | F4 | P0 |
| Counselling and motivation | Coach messages, barrier-solving conversations, streaks | F5 | P1 |
| Nutrition education | Short lessons tied to the user's own swaps; label reading; portion guides | F6 | P1 |
| Practical help: grocery list, simple recipes, meal prep | Weekly grocery list and recipe cards from the plan | F6 | P1 |
| Eating-out and festival guidance | Restaurant and occasion modes | F9 | P1 |
| Hydration advice | Water target and reminders | F5 | P1 |
| Answers questions between visits | Ask-anything chat and voice, grounded in the user's plan | F8 | P0 |
| Printed diet chart and progress report | PDF diet chart and monthly progress report | F7 | P1 |
| Refers to a doctor when needed | Rule-based referral with a clear explanation | Safety | P0 |

## F1. Onboarding: basic form and one AI voice interview

Onboarding is a short form followed by a single voice call with the AI dietitian. When the call ends, the app has everything it needs to write the plan.

### F1.1 Basic form (under 1 minute)

| Field | Type | Validation |
| --- | --- | --- |
| Name | Text | Required |
| Age | Number | 18 to 80; under 18 is blocked with a message |
| Gender | Male / Female / Other | Required; "Other" uses the average of the two BMR equations |
| Height | cm, or ft + in | 120 to 220 cm |
| Current weight | kg | 30 to 250 kg |
| Waist (optional) | cm | Can be added later |
| Preferred language | English / Hindi / Bengali | Sets the interview language |
| Consent | Checkboxes | Terms, disclaimer, voice recording |

### F1.2 AI voice interview (about 8 to 12 minutes)

The agent runs one natural conversation, not a questionnaire. It asks one thing at a time, follows up on vague answers, and skips what it already knows.

**Topics the interview must cover (required slots):**

1. **Goal:** lose, gain or maintain; target weight; target date or preferred pace; the reason behind it (wedding, health, fitness).
2. **Meal pattern:** how many times a day the user eats, and at what times.
3. **Typical day, meal by meal:** breakfast, mid-morning, lunch, evening snack, dinner, late night. For each: the usual items and how much (katori, roti count, glass, piece, plate).
4. **Beverages:** tea or coffee (cups, sugar, milk), juices, soft drinks, alcohol.
5. **Cooking:** who cooks, oil type and roughly how much, fried food frequency.
6. **Eating out:** how often, and what they usually order.
7. **Food style:** veg / eggetarian / non-veg / Jain / vegan; regional cuisine; fasting days; foods they love and refuse to give up; dislikes.
8. **Allergies and intolerances.**
9. **Medical and medications:** any diagnosed condition and any regular medicines (names only). Pregnancy or breastfeeding.
10. **Lifestyle:** job type, exercise (type, days per week), daily steps if known, sleep hours, stress.
11. **Practical limits:** food budget, time to cook, hostel or PG food, travel.

**Interview behaviour:**

- Probes for quantity whenever an answer has none: "How many rotis, usually?"
- Accepts ranges and "it depends". It records weekday and weekend patterns separately if the user mentions a difference.
- The user can interrupt, correct or ask a question at any time.
- Every 3 to 4 topics, a one-line recap so the user can correct it early.
- At the end, a 30-second summary: "You usually eat… Your goal is… Did I get that right?"
- If the call drops, it resumes from the last completed topic. A chat fallback covers the same topics for users who can't talk.

**Completion rule:** the call can end only when all required slots are filled or explicitly marked "unknown". If medical answers trigger a referral, the agent explains that kindly before ending.

**Output:** a structured `FoodProfile` (JSON) extracted from the transcript and validated against a schema. Every meal item is mapped to a food-database ID and a portion in grams, with a confidence score. Items it can't match are listed for the plan step to estimate. The user sees the profile on screen and can edit it.

## F2. Diet plan generation (right after the call)

The plan is ready within 2 minutes of the call. It is the user's own typical day, changed as little as possible to meet a safe target. There is no waiting week: the first 7 days of logs only fine-tune it.

### How the plan is built

1. **Check the goal.** The calorie engine runs the safety checks, BMR, TDEE and offset from the form and interview. It returns targets for kcal, protein, fat, carbs and fibre. An unsafe goal comes back with a safer deadline for the user to accept.
2. **Measure the usual day.** The nutrient calculator totals the `FoodProfile`: kcal and macros per meal, plus the gap to target.
3. **Edit the usual day (optimiser, in code).** It finds the smallest set of changes that brings the day within ±5% of the kcal target and meets the protein target. Allowed changes, each with a "disruption cost":
   - Portion change (at most ±30% per item)
   - Cooking change, e.g. less oil, grilled instead of fried
   - Swap for an exchange food from the same group
   - Add an item (mainly protein or vegetables)
   - Remove an item (sugary drinks, a second dessert) Foods the user said they won't give up are kept and planned around.
4. **Add exchange options.** 2 to 3 alternatives per meal slot with similar calories and protein, drawn from the user's food style.
5. **Pick the pace of change.** The user chooses "Start gently" (default: about 3 changes in week 1, full target by week 3) or "Full plan now".
6. **Write the chart.** The LLM turns the plan into a friendly diet chart, a one-line reason for each change, and a short spoken or written welcome summary. It can only use the numbers the engine gave it.

### Plan contents

- Daily targets: kcal, protein, fibre, water.
- Meal-by-meal chart with times, items, portions in household units and grams, and kcal per meal.
- "Changed from your usual" tags on every edited item, with the reason.
- Exchange options per slot.
- Weekly view, so weekends and fasting days can differ.
- Downloadable PDF diet chart (P1).

### Self-correction in week 1

What people report in an interview differs from what they really eat. After 7 days of logs, the engine compares logged meals with the reported profile. It updates portions and the baseline, then publishes plan v1.1 with a short note on what changed.

### Acceptance criteria

- Plan shown within 2 minutes of the call ending.
- Daily kcal within ±5% of target, and never below the calorie floor.
- Protein at least 90% of target.
- At least 70% of plan items come from the user's usual foods.
- Every change has a visible reason, and every number traces to the engine.

## F3. Food logging: quick by default, deeper on request

Logging has two modes. Quick mode takes seconds and asks almost nothing. Conversation mode starts when the user keeps talking, and the agent then learns as much as a dietitian would in a check-in.

### Quick mode (default)

| Method | What the user does | Agent behaviour |
| --- | --- | --- |
| As planned | Taps "Ate as planned" on a meal | Logs the planned items; no questions |
| As usual | Taps "Ate my usual" | Logs the meal from their profile |
| Voice, one sentence | "Lunch: 2 roti, dal, bhindi" | Parses it; asks at most 2 follow-ups, only if the answer changes kcal by more than about 50 |
| Text | Types the same sentence | Same as voice |
| Exception only | "Everything as planned except samosa at 5" | Logs the plan and adds the exception |
| End-of-day check-in | Answers a 60-second prompt: "Anything different today?" | Fills in unlogged meals as "assumed as planned" unless told otherwise |

Every confirmed log shows one line: the meal's kcal and what's left for the day.

### Conversation mode (when the user wants to talk)

Triggered when the user adds context ("I was stressed, ate a lot at night") or taps "Talk to my dietitian". The agent:

- Asks open questions to understand what happened, why, and how they felt.
- Captures details that matter: the trigger, hunger level, setting (home, office, party), and who they were with.
- Responds as a counsellor, without judging, and offers one practical idea for next time.
- Records any pattern ("late-night eating after work stress") for the coach and the weekly review.
- Changes the plan only through the engine, and says so: "I'll make Thursday dinners a little bigger so you're less hungry at night."

### Logging rules

- Every day gets a status: logged, partly logged, or assumed. The adaptive engine weights days by status.
- Household units (katori, roti, piece, glass, plate, ladle, tsp) are converted to grams per dish.
- Unknown foods are estimated by breaking them into ingredients, marked "estimated", confirmed once, and saved to the user's foods.
- Any log can be edited or deleted for 7 days.
- Photo logging is P2.

## F4 to F9. Follow-up, coaching and support

These features cover the rest of a dietitian's job: regular reviews, motivation, teaching, reports, questions between visits, and special occasions.

### F4. Follow-ups and plan revision (P0)

- **Weekly review (5 minutes, voice or chat):** weigh-in, trend versus plan, what went well and what didn't, then one or two plan changes. The user picks the day and time.
- **Monthly reassessment:** weight, optional waist, goal check, full recalculation by the engine. A new plan version comes with a "what changed" note.
- **Automatic triggers:** a flat weight trend for 3 weeks, a goal reached, or a big life change (travel, illness, new job) starts an early review.
- **Plan history:** every version is kept, so the user can see how the plan evolved.

### F5. Coach: motivation, alerts and habits (P0 for core alerts, P1 for the rest)

| Type | Trigger | Example |
| --- | --- | --- |
| Progress | Weekly trend on track | "0.4 kg down this week; on pace for your June goal." |
| Habit win | A change kept for 7 days | "No-sugar chai for a full week." |
| Meal reminder | User's usual meal time, no log yet | "Lunch time; tap if you ate as planned." |
| Pattern alert | Protein below 80% of target for 3 days | "Add curd or 2 eggs at breakfast." |
| Pattern alert | Weekend intake far above weekdays | "Weekends are eating your deficit; plan Saturday?" |
| Safety alert | Logged intake below the calorie floor | "That's below a safe minimum; please eat more." |
| Hydration | Water below target by evening | "2 more glasses today." |

Rules: alerts fire on patterns over several days, not single meals. At most 3 nudges a day. Streaks reward logging and kept habits, never eating less. Quiet hours are respected.

### F6. Food awareness and education (P1)

- **Lessons tied to the plan:** each change comes with a 30-second explainer ("1 tsp oil ≈ 45 kcal").
- **Topics:** portion sizes with Indian measures, reading food labels, hidden sugar and oil, protein sources for vegetarians, eating out.
- **Grocery list:** generated weekly from the plan.
- **Recipe cards:** simple versions of the user's own dishes with less oil, from a reviewed recipe set.

### F7. Reports (P1)

- PDF diet chart, to print or share with family or whoever cooks.
- Monthly progress report: weight trend, habits kept, average intake versus target.

### F8. Ask anything (P0)

Chat or voice, any time, grounded in the user's profile, plan and logs. Examples: "Can I eat mango?", "What should I order at a dhaba?", "I skipped lunch; what now?". The agent gets numbers only from the engine, and refers medical questions out.

### F9. Occasions and eating out (P1)

- **Festival or wedding mode:** plans the week around the event instead of banning it, e.g. lighter meals before and after.
- **Travel mode:** simpler targets and hotel- or station-food options.
- **Restaurant helper:** best picks from a cuisine type or a menu the user reads out.

## Calorie and nutrition engine

The engine is a pure, unit-tested code module that produces every number in the product. It follows the team's "Calorie Deficit Model for Time-Bound Weight Loss" doc: Inputs → Safety → BMR → TDEE → Calorie offset → Targets. It adds the items below.

| ID | Requirement |
| --- | --- |
| E1 | BMR by Mifflin-St Jeor; TDEE by activity multiplier, defaulting one level lower when the user is unsure |
| E2 | Goal safety: loss of at most 1% of body weight per week; calorie floors of 1,200 kcal (women) and 1,500 kcal (men); deficit of at most 25% of TDEE or 1,000 kcal/day. If unsafe, extend the deadline; never deepen the deficit |
| E3 | BMI bands for Asian Indians: normal 18.0 to 22.9, overweight 23.0 to 24.9, obese 25 and above ([Indian consensus guidelines](https://pmc.ncbi.nlm.nih.gov/articles/PMC7109213/table/Tab1)) |
| E4 | Macro targets: protein 1.2 to 1.5 g/kg/day during weight loss ([evidence](https://pmc.ncbi.nlm.nih.gov/articles/PMC4892287)), calculated on target weight for high BMI; fat and fibre minimums per ICMR-NIN guidelines, confirmed by a dietitian |
| E5 | Weight gain: surplus of 250 to 500 kcal/day; maintenance: target equals TDEE |
| E6 | Weekly budget: daily targets roll up to a weekly budget, so a heavier day can be balanced over the next 2 to 3 days within floor limits |
| E7 | Trend weight: exponential moving average of weigh-ins |
| E8 | Adaptive TDEE: from about week 3, blend observed TDEE (average logged intake + trend change × 7,700 / days) with the formula, weighted by logging completeness |
| E9 | Recalculate every 4 weeks, every 2 to 3 kg change, or on a plateau (flat trend for 3 weeks) |
| E10 | After the goal: step up to maintenance over 2 to 4 weeks |
| E11 | Nutrient calculator: food ID + grams → kcal, protein, carbs, fat, fibre, sugar, sodium, from INDB / IFCT 2017 |
| E12 | Plan optimiser: minimum-disruption edits of the usual day to meet targets (see F2) |
| E13 | Every output carries its inputs and formula version, for audit and the "Why this number?" panel |

**Food data:** the [Indian Nutrient Databank](https://pmc.ncbi.nlm.nih.gov/articles/PMC11277795) (1,095 raw foods and 1,014 Indian recipes, open access) is the primary source. [IFCT 2017](https://nin.res.in/ebooks/IFCT2017.pdf) covers ingredients, USDA FoodData Central fills gaps, and users' confirmed foods are stored separately. A portion table maps household units to grams per dish.

## Safety and compliance

The product serves healthy adults only. Every limit that protects users is enforced in code and covered by tests, so no conversation can talk the agent past it.

### Referral rules (from the form and interview)

| Signal | Action |
| --- | --- |
| Under 18 | Blocked at the form |
| Pregnant or breastfeeding | No deficit; general healthy-eating guidance; advise a doctor |
| Diagnosed diabetes, heart, kidney or liver disease, or thyroid disorder | No calorie plan; general guidance; refer to a doctor or registered dietitian |
| Regular medicines that affect weight, appetite or blood sugar (e.g. insulin or diabetes tablets, thyroid medicine, blood thinners, steroids, weight-loss drugs) | Same as above. The agent never comments on doses or drug-food interactions |
| BMI in the high-risk range (threshold to confirm with a doctor) | Refer before starting a deficit |
| Signs of disordered eating, or repeated logs below the calorie floor | Stop pushing any deficit; respond with care; show support options |

### Guardrails for the agents

- The LLM gets numbers only through engine tools. Responses with numbers the engine didn't produce are blocked by an output check.
- No diagnosis, no medical claims, no supplement or drug advice.
- No shaming language. No praise for eating less than the target.
- A disclaimer at onboarding and on the plan: guidance for healthy adults, not medical advice.
- Medical questions in chat get a polite referral.

### Data and privacy

- Health and food data are sensitive personal data. Take explicit consent at sign-up, following India's Digital Personal Data Protection Act, 2023.
- Interview audio: process it, store only the transcript by default, and keep audio only if the user opts in.
- Encrypt data at rest and in transit. Users can export or delete all their data.
- Send LLM providers only what each call needs, never the user's name or contact details.

### Expert review

Before public launch, a registered dietitian reviews the engine rules, swap and exchange lists, interview script and coach messages, as a one-time paid review.

## Architecture, tech stack and data model

The system has four layers. LLM agents handle language, and a deterministic engine handles every number. Agents reach the engine only through typed tool calls, so they can't invent a calorie value.

&#91;embedded content: system architecture · 4 layers\]

An orchestrator routes each message or call to one agent. The agent calls engine tools such as `get_targets`, `nutrients_for`, `build_plan` and `log_meal`, and words the result for the user.

### Tech stack (free or low cost)

| Part | Choice | Why |
| --- | --- | --- |
| Frontend | Next.js (TypeScript), Tailwind, installable PWA | One codebase; meal-time push reminders on Android before a native app |
| Backend API | Python, FastAPI, Pydantic | Same language as the engine and the voice stack |
| Engine | Plain Python package, pytest with property-based tests | Pure functions; easy to test and audit |
| Plan optimiser | Google OR-Tools (CP-SAT) or PuLP | Minimum-disruption edits as a small integer program |
| Database | PostgreSQL with SQLAlchemy and Alembic | Relational data; free tiers available (e.g. Supabase) |
| Voice | Pipecat over WebRTC; a speech-to-speech model (e.g. Gemini Live) or an STT → LLM → TTS cascade | Low-latency interview; provider swappable behind one interface |
| LLM | Provider-agnostic wrapper; structured JSON outputs validated by Pydantic | Change models without touching features |
| Background jobs | Redis + a job queue (RQ or Celery) | Meal-time nudges, weekly reviews, recalculation |
| Auth | Supabase Auth or Auth.js | Email or phone OTP sign-in |
| Observability | Langfuse (self-hosted) | Trace every agent and tool call; evaluate prompts |

### Core data model

| Table | Key fields |
| --- | --- |
| users | id, name, age, gender, height\_cm, language, consent flags |
| goals | user\_id, type (lose/gain/maintain), target\_kg, target\_date, pace, status |
| food\_profiles | user\_id, version, meal\_pattern, diet\_style, cuisine, allergies, medications, lifestyle, raw transcript ref |
| profile\_meal\_items | profile\_id, slot, food\_id, quantity, unit, grams, confidence, weekday/weekend |
| foods | id, name, aliases (Hindi/Bengali names), source (INDB/IFCT/USDA/user), nutrients per 100 g, food group |
| portions | food\_id, unit (katori, roti, piece…), grams |
| plans | user\_id, version, targets (kcal, protein, fibre, water), pace mode, created\_by\_engine\_version, reason for change |
| plan\_items | plan\_id, day\_type, slot, time, food\_id, grams, unit, change\_tag, reason, is\_option |
| meal\_logs | user\_id, date, slot, source (tap/voice/text/assumed), status, notes |
| log\_items | log\_id, food\_id, grams, kcal, protein, estimated flag |
| weigh\_ins | user\_id, date, weight\_kg, waist\_cm, trend\_kg |
| conversations | user\_id, type (interview/log/review/chat), transcript, extracted JSON, created\_at |
| alerts | user\_id, type, trigger data, sent\_at, response |
| referrals | user\_id, reason, created\_at |

## Non-functional requirements and success metrics

The app must feel as easy as messaging a person. Every flow works on a mid-range Android phone browser over a 4G connection.

### Non-functional requirements

| Area | Requirement |
| --- | --- |
| Voice latency | Agent starts replying within about 1 second of the user finishing speaking |
| Interview length | Median 8 to 12 minutes; hard stop with a resume option at 20 minutes |
| Plan generation | Within 2 minutes of the call ending |
| Logging speed | Median under 15 seconds per meal in quick mode |
| Languages | English and Hindi at launch, including code-mixing; Bengali next |
| Accessibility | Every voice flow has a text equivalent; large tap targets; works one-handed |
| Reliability | Interview resumable after a dropped call; logs saved offline and synced |
| Correctness | Engine test coverage at least 95%; no plan ever breaks a hard limit |
| Cost | LLM and voice cost per active user tracked per month; target set after Phase 1 |
| Privacy | Consent, encryption, export and delete, as in Safety |

### Success metrics

| Metric | Definition | Starting target |
| --- | --- | --- |
| Interview completion | Users who start the call and get a plan | 80% |
| Plan acceptance | Users who accept the first plan without major edits | 70% |
| Logging days | Days per week with any log, including "as planned" | 4 or more |
| 6-week retention | Users active in week 6 | 40% |
| Pace accuracy | Actual trend change as a share of planned change | 70 to 130% |
| Interview accuracy | Profile fields the user confirms without correction | 90% |
| Food parsing | Voice logs parsed correctly without correction | 85% |
| Safety | Plans that break a hard limit | 0 |

Targets are starting guesses; revise them after the first 50 users.

## Release plan and open questions

There are three releases. Each one ships only when the previous one meets its exit criteria.

1. **Web MVP.**
   - Scope: F1 form and voice interview (English and Hindi), F2 plan generation, F3 quick and conversation logging, F4 weekly review, core F5 alerts, F8 ask anything, and the engine with every safety rule.
   - Exit: 50 test users through 6 weeks; interview completion of 80% or more; zero safety breaks.
2. **Web V1.**
   - Scope: adaptive TDEE, F6 education, grocery list and recipes, F7 PDF reports, F9 occasions, Bengali, and dietitian review of all content.
   - Exit: success metric targets met on 200 or more users.
3. **Phone app.**
   - Scope: same backend; native push, home-screen quick log, offline mode, photo logging, step import from Google Fit or Apple Health.

### Open questions

- [ ] Which BMI value triggers a doctor referral under Indian cut-offs?
- [ ] Which registered dietitian will do the one-time review, and when?
- [ ] Voice model for the interview: speech-to-speech, or an STT → LLM → TTS cascade? Decide after a latency and Hindi-quality test.
- [ ] Daily or weekly weigh-ins by default?
- [ ] How does logged exercise change the day's target, if the product later links to an exercise module?
- [ ] Pricing: free, freemium, or subscription; what sits behind a paywall?

## Next steps: building it with Claude Code

Build the engine first, then the text version of every agent, then add voice. Each milestone is one Claude Code session that ends with passing tests and a commit.

### Before the first session

1. Create a Git repo, e.g. `nutrition-agent`.
2. Export this PRD and the calorie engine doc as Markdown into `docs/PRD.md` and `docs/calorie-engine.md`. Claude Code reads them from the repo.
3. Add the `CLAUDE.md` below at the repo root. Claude Code reads it at the start of every session, so it holds the rules it must never break.
4. Download the INDB Excel file and IFCT 2017 data into `data/raw/`.
5. Get API keys (LLM, and later voice) and put them in `.env`, never in code or Git.

### Milestones

| # | Milestone | Done when |
| --- | --- | --- |
| M0 | Repo scaffold: `apps/web` (Next.js), `apps/api` (FastAPI), `packages/engine` (Python), Docker Compose with Postgres and Redis, CI running tests | `docker compose up` runs everything; CI is green |
| M1 | Calorie engine E1 to E10, test-first, persona from the engine doc as a fixture | All engine tests pass; persona numbers match the doc |
| M2 | Food database: import INDB and IFCT, portions table, alias search (Hindi and Bengali names), nutrient calculator E11 | "2 roti" and "1 katori dal" return correct kcal |
| M3 | Database schema and API: users, goals, profiles, plans, logs, weigh-ins; auth | API tests pass; migrations run cleanly |
| M4 | Onboarding: basic form plus the interview agent in **text chat** first, extracting a validated `FoodProfile` | 10 scripted test interviews produce correct profiles |
| M5 | Plan optimiser E12, plan writer agent, diet chart UI with options and reasons | Plans meet every F2 acceptance criterion on test profiles |
| M6 | Logging: quick taps, text parser, conversation mode, weigh-ins, dashboard | Median text log under 15 seconds in manual tests |
| M7 | Voice: Pipecat voice layer for the interview and for logging, reusing the M4 and M6 agents | Full voice interview to plan works end to end in English and Hindi |
| M8 | Follow-ups and coach: weekly review, alerts, scheduled jobs, ask anything | Alerts fire correctly on simulated 4-week log histories |
| M9 | Safety and quality: referral rules, numeric output check, evals with golden transcripts, Langfuse tracing | All safety tests pass; eval scores recorded |
| M10 | Pilot: deploy, onboard test users, measure the success metrics | 50 users onboarded |

### How to work with Claude Code

- Start each milestone in plan mode: ask for a plan, read it, correct it, then let it build.
- One milestone per session. Run `/clear` between milestones so old context doesn't leak in.
- Ask for tests first on anything in `packages/engine`, and read the test cases yourself: they encode the health rules.
- Review every diff before committing. Commit at the end of each milestone.
- When Claude Code gets something wrong twice, add the rule to `CLAUDE.md`.
- Ask it to explain anything you don't understand. You will need to explain this code in reviews and interviews.

### Kickoff prompt for M0

```text
Read CLAUDE.md, docs/PRD.md and docs/calorie-engine.md.
We are starting milestone M0: the repo scaffold.
Propose a folder structure for apps/web (Next.js + TypeScript + Tailwind),
apps/api (FastAPI) and packages/engine (pure Python), plus Docker Compose
with Postgres and Redis, and a GitHub Actions CI that runs the tests.
Show me the plan first. Do not write feature code yet.
```

### CLAUDE.md starter

```markdown
# Nutrition Agent

AI dietitian web app (PWA). Full spec: docs/PRD.md. Calorie maths: docs/calorie-engine.md.

## Non-negotiable rules
- Every calorie, macro, target or limit is computed in packages/engine. The LLM never produces numbers; agents get them from engine tools.
- Hard limits (never bypass, always tested): calorie floor 1200 kcal women / 1500 kcal men; loss <= 1% body weight per week; deficit <= 25% of TDEE and <= 1000 kcal/day; if a goal is unsafe, extend the deadline.
- BMI bands for Asian Indians: normal 18.0-22.9, overweight 23.0-24.9, obese >= 25.
- Users under 18, pregnant, or with listed conditions or medicines get a referral, not a calorie plan.
- Nutrient values come only from the foods table (INDB, IFCT, USDA, confirmed user foods).

## Stack
- apps/web: Next.js + TypeScript + Tailwind, PWA
- apps/api: FastAPI + Pydantic + SQLAlchemy + Alembic, PostgreSQL, Redis jobs
- packages/engine: pure Python, no I/O, pytest (+ hypothesis)
- Voice (from M7): Pipecat; keep the voice provider behind one interface

## Working rules
- Write tests first for engine code. Run all tests before saying a task is done.
- Agent outputs use Pydantic schemas; validate every LLM response.
- Secrets live in .env only.
- Keep functions small and typed. Explain non-obvious choices in comments.
- Update this file when we agree on a new rule.
```
