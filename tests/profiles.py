"""Handcrafted stop sets with known geometry for optimizer tests."""

from __future__ import annotations

from route_optimizer.schemas import Depot, Stop

# Bahawalpur city centre, matching the default depot.
DEPOT = Depot(name="Bahawalpur Depot", lat=29.3956, lng=71.6836)


def make_stop(stop_id: str, d_lat: float, d_lng: float, **kwargs) -> Stop:
    """A stop offset from the depot by (d_lat, d_lng) degrees."""
    return Stop(
        id=stop_id,
        name=f"Stop {stop_id}",
        lat=DEPOT.lat + d_lat,
        lng=DEPOT.lng + d_lng,
        **kwargs,
    )


def square_stops() -> list[Stop]:
    """Four stops at the corners of a square around the depot.

    Input order deliberately zig-zags across diagonals (NE, SW, NW, SE),
    so naive ordering is much worse than the perimeter tour.
    """
    return [
        make_stop("NE", 0.03, 0.03),
        make_stop("SW", -0.03, -0.03),
        make_stop("NW", 0.03, -0.03),
        make_stop("SE", -0.03, 0.03),
    ]


def line_stops() -> list[Stop]:
    """Five stops east of the depot, given farthest-first."""
    return [make_stop(f"L{i}", 0.0, 0.01 * i) for i in (5, 4, 3, 2, 1)]
