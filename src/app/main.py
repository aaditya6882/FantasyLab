"""FastAPI entry point for the FantasyLab backend."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from src.api.routes.prediction_routes import router as prediction_router

app = FastAPI(title="FantasyLab API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(prediction_router)


@app.get("/")
def root() -> dict[str, str]:
    return {"name": "FantasyLab API", "status": "running"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
