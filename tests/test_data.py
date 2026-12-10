"""Synthetic data generation and CSV loading tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from route_optimizer.data import (
    generate_delivery_day,
    load_stops_csv,
    write_stops_csv,
)
from route_optimizer.geo import haversine_km

SAMPLE_CSV = (
    Path(__file__).resolve().parent.parent / "data" / "delivery_stops_sample.csv"
)


def test_generate_day_count_and_unique_ids():
    depot, stops = generate_delivery_day(n_stops=40, seed=42)
    assert len(stops) == 40
    assert len({s.id for s in stops}) == 40
    assert depot.name == "Bahawalpur Depot"


def test_generate_day_is_seeded_and_reproducible():
    _, first = generate_delivery_day(n_stops=20, seed=99)
    _, second = generate_delivery_day(n_stops=20, seed=99)
    assert [(s.id, s.lat, s.lng) for s in first] == [
        (s.id, s.lat, s.lng) for s in second
    ]


def test_generate_day_different_seed_differs():
    _, first = generate_delivery_day(n_stops=20, seed=1)
    _, second = generate_delivery_day(n_stops=20, seed=2)
    assert [(s.lat, s.lng) for s in first] != [(s.lat, s.lng) for s in second]


def test_generate_day_stops_within_radius():
    depot, stops = generate_delivery_day(
        n_stops=60, seed=5, radius_km=8.0, urgent_fraction=0.0
    )
    for stop in stops:
        assert (
            haversine_km(depot.lat, depot.lng, stop.lat, stop.lng) <= 8.0 + 0.05
        )


def test_urgent_fraction_extremes():
    _, none_urgent = generate_delivery_day(
        n_stops=30, seed=5, urgent_fraction=0.0
    )
    assert all(s.priority == "standard" for s in none_urgent)
    _, all_urgent = generate_delivery_day(
        n_stops=30, seed=5, urgent_fraction=1.0
    )
    assert all(s.priority == "urgent" for s in all_urgent)


def test_generate_day_other_city():
    depot, stops = generate_delivery_day(n_stops=10, city="lahore", seed=5)
    assert depot.name == "Lahore Depot"
    assert len(stops) == 10


def test_generate_day_unknown_city_rejected():
    with pytest.raises(ValueError, match="unknown city"):
        generate_delivery_day(city="atlantis")


def test_generate_day_zero_stops_rejected():
    with pytest.raises(ValueError):
        generate_delivery_day(n_stops=0)


def test_csv_round_trip(tmp_path):
    _, stops = generate_delivery_day(n_stops=15, seed=8)
    path = tmp_path / "stops.csv"
    write_stops_csv(stops, path)
    loaded = load_stops_csv(path)
    assert [s.id for s in loaded] == [s.id for s in stops]
    assert loaded[0].lat == stops[0].lat
    assert loaded[0].priority == stops[0].priority


def test_sample_csv_loads():
    stops = load_stops_csv(SAMPLE_CSV)
    assert len(stops) == 40
    assert all(-90 <= s.lat <= 90 and -180 <= s.lng <= 180 for s in stops)


def test_csv_missing_column_rejected(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("id,name,lat\nS1,House 1,29.39\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing required column"):
        load_stops_csv(path)


def test_csv_bad_row_reports_line(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text(
        "id,name,lat,lng\nS1,House 1,not-a-number,71.68\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="line 2"):
        load_stops_csv(path)


def test_csv_empty_rejected(tmp_path):
    path = tmp_path / "empty.csv"
    path.write_text("id,name,lat,lng\n", encoding="utf-8")
    with pytest.raises(ValueError, match="no stops"):
        load_stops_csv(path)
