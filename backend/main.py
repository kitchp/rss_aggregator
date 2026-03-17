"""
RSS Aggregator — FastAPI backend entry point.

Run from the project root with:
    uvicorn backend.main:app --reload --port 8000
"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.routers import pipeline, reports

# ---------------------------------------------------------------------------
# Application
# ---------------------------------------------------------------------------

app = FastAPI(
    title="RSS Aggregator API",
    description=(
        "Backend API for the RSS Aggregator pipeline. "
        "Exposes endpoints to run the email-processing pipeline, "
        "stream real-time logs, and download generated reports."
    ),
    version="2.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

# ---------------------------------------------------------------------------
# CORS — allow the Vite dev server and any configured frontend URL
# ---------------------------------------------------------------------------

_allowed_origins = [
    "http://localhost:5173",   # Vite default
    "http://localhost:3000",   # CRA / alternative dev server
    "http://127.0.0.1:5173",
    "http://127.0.0.1:3000",
]

_frontend_url = os.getenv("FRONTEND_URL", "")
if _frontend_url:
    _allowed_origins.append(_frontend_url)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------

app.include_router(pipeline.router, prefix="/api/pipeline", tags=["Pipeline"])
app.include_router(reports.router, prefix="/api/reports", tags=["Reports"])


# ---------------------------------------------------------------------------
# Health check
# ---------------------------------------------------------------------------


@app.get("/health", tags=["Health"])
async def health() -> dict:
    """Simple liveness probe."""
    return {"status": "ok"}
