from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from nutrition_engine import FORMULA_VERSION

from .routes import dev, foods, goals, interview, logs, me, profiles
from .settings import settings

app = FastAPI(title="Nutrition Agent API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

for module in (me, goals, profiles, interview, logs, foods, dev):
    app.include_router(module.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "engine_version": FORMULA_VERSION}
