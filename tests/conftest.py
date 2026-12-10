"""Shared fixtures: known settings and a seeded synthetic day."""

from __future__ import annotations

import pytest

from route_optimizer.config import Settings
from route_optimizer.data import generate_delivery_day


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Round-number settings so fuel/time math is easy to verify."""
    return Settings(
        fuel_price_pkr_per_litre=300.0,
        avg_speed_kmh=30.0,
        vehicle_km_per_litre=30.0,
        service_minutes_per_stop=5.0,
        random_seed=42,
    )


@pytest.fixture(scope="session")
def sample_day():
    """A 30-stop standard-priority day in Bahawalpur."""
    return generate_delivery_day(
        n_stops=30, city="bahawalpur", seed=7, urgent_fraction=0.0
    )
