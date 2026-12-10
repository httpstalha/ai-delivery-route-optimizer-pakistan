"""FastAPI endpoint tests via TestClient."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from route_optimizer.api import app
from tests.profiles import DEPOT, make_stop, square_stops

client = TestClient(app)


def _payload(stops, **extra):
    body = {
        "depot": DEPOT.model_dump(),
        "stops": [s.model_dump() for s in stops],
    }
    body.update(extra)
    return body


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert "version" in response.json()


def test_optimize_square_route():
    response = client.post("/optimize", json=_payload(square_stops()))
    assert response.status_code == 200
    data = response.json()
    assert len(data["routes"]) == 1
    visited = [s["id"] for s in data["routes"][0]["stops"]]
    assert sorted(visited) == ["NE", "NW", "SE", "SW"]
    assert data["totals"]["total_km"] < data["naive_totals"]["total_km"]
    assert data["savings"]["percent_km_saved"] > 0
    assert data["savings"]["fuel_cost_saved_pkr"] > 0


def test_optimize_default_depot():
    stops = [make_stop("A", 0.01, 0.0), make_stop("B", 0.0, 0.01)]
    response = client.post(
        "/optimize", json={"stops": [s.model_dump() for s in stops]}
    )
    assert response.status_code == 200
    assert response.json()["depot"]["lat"] == pytest.approx(29.3956)


def test_optimize_urgent_first():
    stops = [
        make_stop("NEAR", 0.001, 0.0),
        make_stop("URGENT", 0.05, 0.0, priority="urgent"),
    ]
    response = client.post("/optimize", json=_payload(stops))
    assert response.status_code == 200
    ordered = response.json()["routes"][0]["stops"]
    assert ordered[0]["id"] == "URGENT"


def test_optimize_multi_rider_split():
    stops = [make_stop(f"S{i}", 0.005 * i, 0.003 * i) for i in range(1, 21)]
    response = client.post(
        "/optimize", json=_payload(stops, max_stops_per_route=8)
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["routes"]) == 3
    assert data["totals"]["stops_count"] == 20


def test_compare_endpoint():
    response = client.post("/compare", json=_payload(square_stops()))
    assert response.status_code == 200
    data = response.json()
    assert data["optimized"]["total_km"] <= data["nearest_neighbour"]["total_km"]
    assert data["optimized"]["total_km"] < data["naive"]["total_km"]
    assert data["stops_count"] == 4


def test_demo_endpoint():
    response = client.get("/demo", params={"city": "lahore", "n_stops": 10})
    assert response.status_code == 200
    data = response.json()
    assert data["totals"]["stops_count"] == 10
    assert data["depot"]["name"] == "Lahore Depot"


def test_demo_unknown_city_rejected():
    response = client.get("/demo", params={"city": "atlantis"})
    assert response.status_code == 422


def test_empty_stops_rejected():
    response = client.post("/optimize", json={"stops": []})
    assert response.status_code == 422


def test_invalid_coordinates_rejected():
    body = _payload(square_stops())
    body["stops"][0]["lat"] = 123.0
    response = client.post("/optimize", json=body)
    assert response.status_code == 422


def test_duplicate_stop_ids_rejected():
    stops = [make_stop("DUP", 0.01, 0.0), make_stop("DUP", 0.02, 0.0)]
    response = client.post("/optimize", json=_payload(stops))
    assert response.status_code == 422


def test_bad_time_window_rejected():
    body = _payload([make_stop("A", 0.01, 0.0)])
    body["stops"][0]["time_window_start"] = "25:99"
    response = client.post("/optimize", json=body)
    assert response.status_code == 422


def test_reversed_time_window_rejected():
    body = _payload([make_stop("A", 0.01, 0.0)])
    body["stops"][0]["time_window_start"] = "14:00"
    body["stops"][0]["time_window_end"] = "09:00"
    response = client.post("/optimize", json=body)
    assert response.status_code == 422
