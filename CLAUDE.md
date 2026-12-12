# Nutrition Agent

AI dietitian web app (PWA). Full spec: docs/PRD.md. Calorie maths: docs/calorie-engine.md.
Product decisions and provisional values: docs/decisions.md.

## Non-negotiable rules
- Every calorie, macro, target or limit is computed in packages/engine. The LLM never produces numbers; agents get them from engine tools.
- Hard limits (never bypass, always tested): calorie floor 1200 kcal women / 1500 kcal men (and "other"); loss <= 1% body weight per week; deficit <= 25% of TDEE and <= 1000 kcal/day; if a goal is unsafe, extend the deadline.
- BMI bands for Asian Indians: normal 18.0-22.9, overweight 23.0-24.9, obese >= 25. BMI >= 35 is referred before any deficit; BMI < 18.0 cannot lose weight.
- Users under 18, pregnant, or with listed conditions or medicines get a referral, not a calorie plan.
- Nutrient values come only from the foods table (INDB, IFCT, USDA, composites of those, confirmed user foods). Never type a nutrient value into code or a prompt.
- A core food never points at an INDB record flagged by quality checks; fooddb-build fails if it does. INDB data is downloaded at build time, never committed.
- Any change to a formula or constant in packages/engine bumps FORMULA_VERSION.

## Product process
- Product-level decisions are confirmed with the owner (Ritam) before building; record them in docs/decisions.md.
- MVP uses free tiers only: Gemini Flash (LLM), Supabase (Postgres + Auth), Vercel (web), Render (API), Upstash (Redis).
- Repo is public: never commit secrets, real user data or transcripts.

## Stack
- apps/web: Next.js + TypeScript + Tailwind, PWA
- apps/api: FastAPI + Pydantic + SQLAlchemy + Alembic, PostgreSQL, Redis jobs
- packages/engine: pure Python, no I/O, pytest (+ hypothesis), coverage >= 95%
- packages/fooddb: food data import, quality checks, curated core list (data/), portions, search, meal-text parser
- Python workspace managed by uv (root pyproject.toml). Node app managed by npm in apps/web.
- Voice (from M7): Pipecat; keep the voice provider behind one interface

## Commands
- `uv sync --all-packages` then `uv run pytest packages/engine` / `uv run pytest apps/api`
- `uv run fooddb-download && uv run fooddb-build` then `uv run pytest packages/fooddb`
- `uv run fooddb-build --usda-snapshot` after adding a USDA food to the curated data
- API tests need Postgres: `docker compose up -d db` (host port 15432); they create and migrate `nutrition_test`
- Migrations: `cd apps/api && uv run alembic revision --autogenerate -m "..."` / `uv run alembic upgrade head`; new tables must enable row-level security in the migration
- `uv run interview-eval [--only p01]` runs the live interview personas against Gemini (not in CI; free-tier quota)
- `uv run ruff check .`
- `cd apps/web && npm run dev` / `npm run lint` / `npm run build`
- `docker compose up` runs Postgres, Redis, API and web locally

## Working rules
- Write tests first for engine code. Run all tests before saying a task is done.
- Agent outputs use Pydantic schemas; validate every LLM response.
- All LLM calls go through apps/api/src/nutrition_api/llm.py (the `LLM` protocol); tests use the scripted fake in apps/api/tests/fakes.py, never the real API.
- Free tier: one LLM call per user turn where possible. Code, not the model, decides completeness, safety and every number.
- Secrets live in .env only.
- Keep functions small and typed. Explain non-obvious choices in comments.
- Update this file when we agree on a new rule.
