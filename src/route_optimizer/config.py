"""Runtime configuration for the delivery route optimizer.

Settings are read from environment variables (see ``.env.example``) with
sensible defaults for a Pakistani city delivery operation, so the project
runs out of the box with no setup. Fuel price in particular should be set
to the current local pump price — it changes often.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache


@dataclass(frozen=True)
class Settings:
    """Application settings.

    Attributes:
        fuel_price_pkr_per_litre: Petrol price in PKR per litre, used to
            turn fuel litres into a rupee cost. Set ``FUEL_PRICE_PKR`` to
            the current pump price.
        avg_speed_kmh: Average riding speed in city traffic (km/h), used
            for the time estimate. 25 km/h is realistic for a loaded
            delivery bike in Pakistani city traffic.
        vehicle_km_per_litre: Fuel economy of the delivery vehicle
            (km per litre). ~35 km/l is typical for a 70-125cc bike.
        service_minutes_per_stop: Minutes spent at each stop (parking,
            handing over the parcel, collecting cash) added to the riding
            time.
        random_seed: Seed for synthetic delivery-day generation.
    """

    fuel_price_pkr_per_litre: float = 280.0
    avg_speed_kmh: float = 25.0
    vehicle_km_per_litre: float = 35.0
    service_minutes_per_stop: float = 4.0
    random_seed: int = 42


def _env_positive_float(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = float(raw)
    except ValueError:
        return default
    return value if value > 0 else default


def _env_int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings built from the environment."""
    defaults = Settings()
    return Settings(
        fuel_price_pkr_per_litre=_env_positive_float(
            "FUEL_PRICE_PKR", defaults.fuel_price_pkr_per_litre
        ),
        avg_speed_kmh=_env_positive_float("AVG_SPEED_KMH", defaults.avg_speed_kmh),
        vehicle_km_per_litre=_env_positive_float(
            "VEHICLE_KM_PER_LITRE", defaults.vehicle_km_per_litre
        ),
        service_minutes_per_stop=_env_positive_float(
            "SERVICE_MINUTES_PER_STOP", defaults.service_minutes_per_stop
        ),
        random_seed=_env_int("RANDOM_SEED", defaults.random_seed),
    )
