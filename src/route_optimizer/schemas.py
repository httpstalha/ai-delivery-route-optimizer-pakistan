"""Pydantic schemas for depots, stops, requests and results.

The same models validate API input, CSV rows and CLI data, so every entry
point enforces identical rules (valid coordinates, sane time windows).
"""

from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

_TIME_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

Priority = Literal["standard", "urgent"]

# Default depot: Bahawalpur city centre. Override per request.
DEFAULT_DEPOT_LAT = 29.3956
DEFAULT_DEPOT_LNG = 71.6836


class Depot(BaseModel):
    """Where every route starts (and, by default, ends)."""

    name: str = "Depot"
    lat: float = Field(default=DEFAULT_DEPOT_LAT, ge=-90, le=90)
    lng: float = Field(default=DEFAULT_DEPOT_LNG, ge=-180, le=180)


class Stop(BaseModel):
    """One delivery stop.

    ``priority="urgent"`` stops are always sequenced before standard
    stops on the same route (same-day / express parcels first). The
    optional time window is carried through to the output for the
    rider's reference; it does not constrain the optimizer in this
    version (see README limitations).
    """

    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    priority: Priority = "standard"
    time_window_start: str | None = None
    time_window_end: str | None = None

    @field_validator("time_window_start", "time_window_end")
    @classmethod
    def _check_time_format(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        if not _TIME_RE.match(value):
            raise ValueError(f"time must be HH:MM (24h), got {value!r}")
        return value

    @model_validator(mode="after")
    def _check_window_order(self) -> Stop:
        if (
            self.time_window_start
            and self.time_window_end
            and self.time_window_end <= self.time_window_start
        ):
            raise ValueError("time_window_end must be after time_window_start")
        return self


class RouteRequest(BaseModel):
    """Input for ``POST /optimize`` and ``POST /compare``."""

    depot: Depot = Field(default_factory=Depot)
    stops: list[Stop] = Field(min_length=1, max_length=500)
    max_stops_per_route: int | None = Field(default=None, ge=1, le=500)
    return_to_depot: bool = True

    @model_validator(mode="after")
    def _check_unique_ids(self) -> RouteRequest:
        ids = [s.id for s in self.stops]
        if len(set(ids)) != len(ids):
            raise ValueError("stop ids must be unique")
        return self


class OrderedStop(BaseModel):
    """A stop placed in a route, with leg and cumulative distance."""

    sequence: int
    id: str
    name: str
    lat: float
    lng: float
    priority: Priority
    time_window_start: str | None = None
    time_window_end: str | None = None
    leg_km: float = Field(description="Distance from the previous point (depot or stop)")
    cumulative_km: float


class RouteMetrics(BaseModel):
    """Distance / time / fuel summary for one route or a whole day."""

    stops_count: int
    total_km: float
    est_minutes: float
    fuel_litres: float
    fuel_cost_pkr: float


class SingleRoute(BaseModel):
    """One rider's route."""

    rider: int
    stops: list[OrderedStop]
    metrics: RouteMetrics


class Savings(BaseModel):
    """Optimized route versus naive input ordering (positive = saved)."""

    km_saved: float
    percent_km_saved: float
    minutes_saved: float
    fuel_litres_saved: float
    fuel_cost_saved_pkr: float


class RouteResult(BaseModel):
    """Full optimization result returned by ``POST /optimize``."""

    depot: Depot
    method: str
    return_to_depot: bool
    routes: list[SingleRoute]
    totals: RouteMetrics
    naive_totals: RouteMetrics
    savings: Savings


class CompareResult(BaseModel):
    """Naive vs nearest-neighbour vs NN + 2-opt, for ``POST /compare``."""

    stops_count: int
    naive: RouteMetrics
    nearest_neighbour: RouteMetrics
    optimized: RouteMetrics
    savings: Savings
