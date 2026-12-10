"""FastAPI service for the delivery route optimizer.

Endpoints
---------
- ``GET  /health``   — liveness + version
- ``POST /optimize`` — depot + stops in, optimized route(s), metrics and
  savings vs naive input ordering out
- ``POST /compare``  — naive vs nearest-neighbour vs NN + 2-opt metrics
- ``GET  /demo``     — optimize a synthetic delivery day (no input needed)
"""

from __future__ import annotations

from fastapi import FastAPI, Query

from . import __version__
from .config import get_settings
from .data import CITIES, generate_delivery_day
from .optimizer import compare_methods, optimize_route
from .schemas import CompareResult, RouteRequest, RouteResult

app = FastAPI(
    title="AI Delivery Route Optimizer — Pakistan",
    description=(
        "Optimizes daily last-mile delivery routes for Pakistani courier "
        "operations with nearest-neighbour + 2-opt, and quantifies the "
        "distance, time and fuel saved versus naive input ordering."
    ),
    version=__version__,
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__}


@app.post("/optimize", response_model=RouteResult)
def optimize(request: RouteRequest) -> RouteResult:
    """Return the optimized visiting order with metrics and savings."""
    return optimize_route(
        depot=request.depot,
        stops=request.stops,
        settings=get_settings(),
        max_stops_per_route=request.max_stops_per_route,
        return_to_depot=request.return_to_depot,
    )


@app.post("/compare", response_model=CompareResult)
def compare(request: RouteRequest) -> CompareResult:
    """Compare naive, nearest-neighbour and NN + 2-opt on one route."""
    return compare_methods(
        depot=request.depot,
        stops=request.stops,
        settings=get_settings(),
        return_to_depot=request.return_to_depot,
    )


@app.get("/demo", response_model=RouteResult)
def demo(
    city: str = Query(default="bahawalpur", description=f"One of {sorted(CITIES)}"),
    n_stops: int = Query(default=25, ge=1, le=200),
    seed: int = Query(default=42),
    max_stops_per_route: int | None = Query(default=None, ge=1, le=200),
) -> RouteResult:
    """Optimize a synthetic delivery day — handy for a first look."""
    if city not in CITIES:
        from fastapi import HTTPException

        raise HTTPException(
            status_code=422,
            detail=f"unknown city {city!r}; choose from {sorted(CITIES)}",
        )
    depot, stops = generate_delivery_day(n_stops=n_stops, city=city, seed=seed)
    return optimize_route(
        depot=depot,
        stops=stops,
        settings=get_settings(),
        max_stops_per_route=max_stops_per_route,
    )
