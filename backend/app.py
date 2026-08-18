"""FastAPI application serving per-town home-value estimates.

Every number returned here is derived from observed Zillow ZHVI data. When the
data cannot support an estimate, the API returns an error rather than a value.
"""
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.model import predict
from backend.registry import (
    MIN_OBSERVATIONS,
    InsufficientHistory,
    ModelRegistry,
    UnknownTown,
    build_registry,
)

MIN_YEAR = 2012
MAX_YEAR = 2035
MODEL_DESCRIPTION = "log-linear OLS on Zillow ZHVI, 2012+"

app = FastAPI(
    title="LI Housing Estimator API",
    description=(
        "Per-town home-value estimates for Nassau and Suffolk counties, from "
        "log-linear regressions fit on Zillow ZHVI data (2012 onward)."
    ),
    version="1.0.0",
)

# The frontend is opened as static files, so its origin may be null or any
# localhost port. These endpoints are read-only and carry no credentials.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)

# Fitting ~188 tiny regressions takes a fraction of a second. We build the
# registry on first use rather than at import time so that importing this
# module (in tests, or for tooling) does not require the dataset on disk.
# Tests replace this object directly.
_registry: ModelRegistry | None = None


def _get_registry() -> ModelRegistry:
    global _registry
    if _registry is None:
        _registry = build_registry()
    return _registry


@app.exception_handler(UnknownTown)
async def _unknown_town_handler(_request, exc: UnknownTown):
    return JSONResponse(
        status_code=404,
        content={
            "error": "unknown town",
            "town": exc.town,
            "suggestions": exc.suggestions,
        },
    )


@app.exception_handler(InsufficientHistory)
async def _insufficient_history_handler(_request, exc: InsufficientHistory):
    return JSONResponse(
        status_code=409,
        content={
            "error": "insufficient history",
            "town": exc.town,
            "observations": exc.observations,
            "required": MIN_OBSERVATIONS,
            "detail": str(exc),
        },
    )


@app.get("/api/health")
def health():
    return {"status": "ok", "towns": len(_get_registry().towns())}


@app.get("/api/towns")
def towns():
    """All Long Island towns in the dataset, with whether each can be modeled."""
    return {
        "towns": [
            {
                "town": t.town,
                "county": t.county,
                "observations": t.observations,
                "modelable": t.modelable,
            }
            for t in _get_registry().towns()
        ]
    }


@app.get("/api/estimate")
def estimate(
    town: str = Query(..., description="Town name, e.g. 'Garden City'"),
    year: int = Query(..., description=f"Year to estimate, {MIN_YEAR}-{MAX_YEAR}"),
):
    """Estimated home value for a town in a given year, with a 95% interval."""
    if year < MIN_YEAR or year > MAX_YEAR:
        raise HTTPException(
            status_code=400,
            detail=(
                f"year must be between {MIN_YEAR} and {MAX_YEAR}; the model is "
                f"fit on {MIN_YEAR}+ data and extrapolating beyond {MAX_YEAR} "
                "is not a defensible forecast"
            ),
        )

    model = _get_registry().get(town)
    result = predict(model, year)

    return {
        "town": model.town,
        "county": model.county,
        "year": year,
        "estimate": round(result.estimate),
        "interval": {
            "low": round(result.low),
            "high": round(result.high),
            "confidence": 0.95,
        },
        "annual_appreciation": round(model.annual_appreciation, 4),
        "r_squared": round(model.r_squared, 3),
        "observations": model.n,
        "data_range": f"{model.first_date[:7]} to {model.last_date[:7]}",
        "extrapolated": result.extrapolated,
        "model": MODEL_DESCRIPTION,
    }


@app.get("/api/town/{town}/history")
def history(town: str):
    """The town's observed ZHVI series, for plotting alongside the model."""
    series = _get_registry().series_for(town)
    return {
        "town": series.town,
        "county": series.county,
        "points": [
            {"t": round(t, 4), "value": v}
            for t, v in zip(series.times, series.values)
        ],
    }
