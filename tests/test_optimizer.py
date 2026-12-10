"""Optimizer tests: NN construction, 2-opt, metrics, savings, splitting."""

from __future__ import annotations

import math

import pytest

from route_optimizer.data import generate_delivery_day
from route_optimizer.geo import distance_matrix, haversine_km
from route_optimizer.optimizer import (
    compare_methods,
    metrics_for,
    nearest_neighbour_order,
    optimize_route,
    route_distance,
    two_opt,
)
from tests.profiles import DEPOT, line_stops, make_stop, square_stops


def _matrix(depot, stops):
    return distance_matrix(
        [(depot.lat, depot.lng)] + [(s.lat, s.lng) for s in stops]
    )


# --- nearest neighbour ---------------------------------------------------


def test_nn_visits_every_stop_exactly_once(sample_day):
    depot, stops = sample_day
    order = nearest_neighbour_order(_matrix(depot, stops), list(range(1, 31)))
    assert sorted(order) == list(range(1, 31))


def test_nn_is_deterministic(sample_day):
    depot, stops = sample_day
    matrix = _matrix(depot, stops)
    nodes = list(range(1, len(stops) + 1))
    assert nearest_neighbour_order(matrix, nodes) == nearest_neighbour_order(
        matrix, nodes
    )


def test_nn_picks_closest_first_on_a_line():
    stops = line_stops()  # farthest-first input
    order = nearest_neighbour_order(_matrix(DEPOT, stops), [1, 2, 3, 4, 5])
    visited = [stops[node - 1].id for node in order]
    assert visited == ["L1", "L2", "L3", "L4", "L5"]


def test_nn_visits_urgent_stops_first():
    stops = [
        make_stop("NEAR", 0.001, 0.0),
        make_stop("FAR-URGENT", 0.05, 0.0, priority="urgent"),
        make_stop("MID", 0.01, 0.0),
    ]
    order = nearest_neighbour_order(_matrix(DEPOT, stops), [1, 2, 3], {2})
    assert order[0] == 2


# --- 2-opt ---------------------------------------------------------------


def test_two_opt_never_worsens_route():
    for seed in range(10):
        depot, stops = generate_delivery_day(
            n_stops=25, seed=seed, urgent_fraction=0.0
        )
        matrix = _matrix(depot, stops)
        nodes = list(range(1, len(stops) + 1))
        nn = nearest_neighbour_order(matrix, nodes)
        improved = two_opt(nn, matrix)
        assert route_distance(improved, matrix) <= route_distance(nn, matrix) + 1e-9
        assert sorted(improved) == nodes


def test_two_opt_untangles_crossing_route():
    # Depot at centre, four corners; order zig-zags across the diagonals.
    side = math.sqrt(2)
    matrix = [
        [0.0, 1.0, 1.0, 1.0, 1.0],
        [1.0, 0.0, side, 2.0, side],
        [1.0, side, 0.0, side, 2.0],
        [1.0, 2.0, side, 0.0, side],
        [1.0, side, 2.0, side, 0.0],
    ]
    crossing = [1, 3, 2, 4]
    improved = two_opt(crossing, matrix)
    # Optimal perimeter tour: 1 + 3*sqrt(2) + 1.
    assert route_distance(improved, matrix) == pytest.approx(
        2 + 3 * side, abs=1e-6
    )
    assert route_distance(improved, matrix) < route_distance(crossing, matrix)


def test_two_opt_respects_urgent_boundary():
    stops = [
        make_stop("U1", 0.04, 0.04, priority="urgent"),
        make_stop("S1", 0.001, 0.0),
        make_stop("U2", -0.04, -0.04, priority="urgent"),
        make_stop("S2", -0.001, 0.0),
        make_stop("S3", 0.0, 0.002),
    ]
    result = optimize_route(DEPOT, stops)
    priorities = [s.priority for s in result.routes[0].stops]
    assert priorities[:2] == ["urgent", "urgent"]
    assert priorities[2:] == ["standard"] * 3


def test_two_opt_short_routes_unchanged():
    matrix = _matrix(DEPOT, line_stops()[:2])
    assert two_opt([1, 2], matrix) == [1, 2]
    assert two_opt([1], matrix) == [1]
    assert two_opt([], matrix) == []


# --- end-to-end optimization ---------------------------------------------


def test_optimized_beats_or_matches_naive_on_seeded_days(settings):
    for seed in range(15):
        depot, stops = generate_delivery_day(
            n_stops=30, seed=100 + seed, urgent_fraction=0.0
        )
        result = optimize_route(depot, stops, settings=settings)
        assert result.totals.total_km <= result.naive_totals.total_km + 1e-6
        assert result.savings.percent_km_saved >= 0


def test_square_route_is_perimeter_not_zigzag(settings):
    result = optimize_route(DEPOT, square_stops(), settings=settings)
    # Perimeter tour saves ~18% over the diagonal zig-zag on this geometry.
    assert result.totals.total_km < result.naive_totals.total_km * 0.85
    assert {s.id for s in result.routes[0].stops} == {"NE", "SW", "NW", "SE"}


def test_single_stop_route(settings):
    stop = make_stop("ONLY", 0.01, 0.0)
    result = optimize_route(DEPOT, [stop], settings=settings)
    one_way = haversine_km(DEPOT.lat, DEPOT.lng, stop.lat, stop.lng)
    assert result.totals.total_km == pytest.approx(2 * one_way, abs=0.01)
    assert result.savings.km_saved == pytest.approx(0.0, abs=0.01)


def test_empty_stops_rejected():
    with pytest.raises(ValueError):
        optimize_route(DEPOT, [])
    with pytest.raises(ValueError):
        compare_methods(DEPOT, [])


def test_duplicate_coordinates_handled(settings):
    stops = [make_stop(f"D{i}", 0.01, 0.01) for i in range(4)]
    result = optimize_route(DEPOT, stops, settings=settings)
    assert len(result.routes[0].stops) == 4
    assert result.totals.total_km > 0


def test_legs_and_cumulative_are_consistent(sample_day, settings):
    depot, stops = sample_day
    result = optimize_route(depot, stops, settings=settings)
    route = result.routes[0]
    running = 0.0
    for stop in route.stops:
        running += stop.leg_km
        assert stop.cumulative_km == pytest.approx(running, abs=0.01)
    last = route.stops[-1]
    return_leg = haversine_km(last.lat, last.lng, depot.lat, depot.lng)
    assert running + return_leg == pytest.approx(
        result.totals.total_km, abs=0.05
    )


def test_no_return_to_depot_is_shorter(settings):
    stops = line_stops()
    with_return = optimize_route(DEPOT, stops, settings=settings)
    without = optimize_route(
        DEPOT, stops, settings=settings, return_to_depot=False
    )
    assert without.totals.total_km < with_return.totals.total_km
    assert without.return_to_depot is False


# --- metrics & savings math ----------------------------------------------


def test_metrics_fuel_and_cost_math(settings):
    # 60 km at 30 km/l = 2 litres; at PKR 300/litre = PKR 600.
    m = metrics_for(60.0, stops_count=10, settings=settings)
    assert m.fuel_litres == pytest.approx(2.0)
    assert m.fuel_cost_pkr == pytest.approx(600.0)


def test_metrics_time_includes_service_minutes(settings):
    # 60 km at 30 km/h = 120 min riding + 10 stops x 5 min = 170 min.
    m = metrics_for(60.0, stops_count=10, settings=settings)
    assert m.est_minutes == pytest.approx(170.0)


def test_savings_math_is_consistent(sample_day, settings):
    depot, stops = sample_day
    result = optimize_route(depot, stops, settings=settings)
    s, naive, opt = result.savings, result.naive_totals, result.totals
    assert s.km_saved == pytest.approx(
        naive.total_km - opt.total_km, abs=0.01
    )
    assert s.percent_km_saved == pytest.approx(
        s.km_saved / naive.total_km * 100, abs=0.1
    )
    assert s.fuel_cost_saved_pkr == pytest.approx(
        naive.fuel_cost_pkr - opt.fuel_cost_pkr, abs=0.1
    )
    assert s.minutes_saved == pytest.approx(
        naive.est_minutes - opt.est_minutes, abs=0.2
    )


# --- multi-rider splitting ------------------------------------------------


def test_max_stops_per_route_splits_day(settings):
    depot, stops = generate_delivery_day(
        n_stops=40, seed=3, urgent_fraction=0.0
    )
    result = optimize_route(
        depot, stops, settings=settings, max_stops_per_route=15
    )
    assert len(result.routes) == 3  # 15 + 15 + 10
    assert all(r.metrics.stops_count <= 15 for r in result.routes)
    visited = [s.id for r in result.routes for s in r.stops]
    assert sorted(visited) == sorted(s.id for s in stops)
    assert result.totals.stops_count == 40


def test_max_stops_above_day_size_is_single_route(sample_day, settings):
    depot, stops = sample_day
    result = optimize_route(
        depot, stops, settings=settings, max_stops_per_route=100
    )
    assert len(result.routes) == 1


def test_split_day_still_saves_vs_naive(settings):
    depot, stops = generate_delivery_day(
        n_stops=40, seed=11, urgent_fraction=0.0
    )
    result = optimize_route(
        depot, stops, settings=settings, max_stops_per_route=10
    )
    assert result.totals.total_km < result.naive_totals.total_km


# --- compare --------------------------------------------------------------


def test_compare_methods_ordering(sample_day, settings):
    depot, stops = sample_day
    result = compare_methods(depot, stops, settings=settings)
    assert result.optimized.total_km <= result.nearest_neighbour.total_km + 1e-6
    assert result.optimized.total_km <= result.naive.total_km + 1e-6
    assert result.stops_count == len(stops)
