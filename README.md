# Nutrition Agent

An AI dietitian for healthy adults in India. One conversation captures what you already eat, and a safe, personal diet plan built from your own meals is ready right after. Then it supports you every day: easy logging, weekly reviews and plan changes.

> Guidance for healthy adults, not medical advice. Users with medical conditions, relevant medicines, pregnancy or a BMI of 35 or more are referred to a doctor.

**Status:** MVP in progress (free-tier stack). See [docs/PRD.md](docs/PRD.md) for the full spec and [docs/decisions.md](docs/decisions.md) for decisions made so far.

## How it works

LLM agents handle language; a deterministic, fully tested engine produces every number. Agents reach the engine only through typed tool calls, so they can't invent a calorie value.

| Path | What |
| --- | --- |
| `packages/engine` | Pure Python calorie and nutrition engine: BMR, TDEE, safe targets, macros, trend weight, adaptive TDEE, nutrient calculator |
| `packages/fooddb` | Food database: INDB recipes + USDA basics, quality checks, 158 reviewed core foods with Hindi and Bengali names, portions, search, and a parser for "2 roti, 1 katori dal" |
| `apps/api` | FastAPI backend |
| `apps/web` | Next.js PWA |
| `docs/` | PRD, calorie engine spec, decisions log |

## Run locally

Needs [uv](https://docs.astral.sh/uv/), Node 22+, and Docker (optional).

```bash
cp .env.example .env            # add a free Gemini key; DEV_AUTH=true to sign in without Supabase
uv sync --all-packages
uv run pytest packages/engine   # engine tests, coverage >= 95%
uv run fooddb-download          # INDB data (not committed: no licence file upstream)
uv run fooddb-build             # builds data/processed/foods.json
uv run pytest packages/fooddb
docker compose up -d db redis   # Postgres on :15432, Redis on :6379
uv run pytest apps/api          # uses a nutrition_test database
(cd apps/api && uv run alembic upgrade head)
uv run uvicorn nutrition_api.main:app --reload   # API on :8000
uv run interview-eval           # live interview check (needs GEMINI_API_KEY)

cd apps/web && npm install && npm run dev        # web on :3000
```

Or everything at once: `docker compose up`.

## Milestones

- [x] M0 Repo scaffold, CI
- [x] M1 Calorie engine (E1-E10)
- [x] M2 Food database (INDB, USDA) and nutrient calculator
- [x] M3 Database schema, API, auth
- [ ] M4 Onboarding interview (text chat first): built; live eval pending a Gemini key
- [ ] M5 Plan optimiser and diet chart
- [ ] M6 Logging
- [ ] M7 Voice
- [ ] M8 Follow-ups and coach
- [ ] M9 Safety and quality evals
- [ ] M10 Pilot
