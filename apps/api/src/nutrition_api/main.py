from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from nutrition_engine import FORMULA_VERSION

from .settings import settings

app = FastAPI(title="Nutrition Agent API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "engine_version": FORMULA_VERSION}
