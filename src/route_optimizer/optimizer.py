"""Route optimization: nearest-neighbour construction + 2-opt improvement.

Pure Python and fully deterministic (ties always break toward the lowest
stop index), so the same input always produces the same route — important
when a rider is handed a printed sequence.

How it works
------------
1. **Naive baseline** — stops visited in input order. This is what
   happens today when a rider works down a printed list, and it is the
   yardstick every saving is measured against.
2. **Nearest neighbour** — from the depot, repeatedly ride to the
   closest unvisited stop. Fast and usually decent, but greedy choices
   early can strand a far stop for an expensive final leg.
3. **2-opt** — repeatedly find two legs that cross (or otherwise waste
   distance) and reverse the segment between them whenever that shortens
   the route, until no improving reversal exists. 2-opt never makes a
   route worse, so NN + 2-opt is always at least as good as NN alone.

Urgent stops are sequenced before standard stops: construction visits
the urgent set first, and 2-opt is not allowed to reverse a segment
across the urgent/standard boundary, so the guarantee survives
improvement. That can cost a little distance — it is the price of
express parcels going first, and the savings figure shows it honestly.

With ``max_stops_per_route`` set, a full nearest-neighbour tour is
chunked into rider-sized groups (geographically neighbouring stops stay
together, urgent stops land on the first rider(s)) and each group is
then optimized as its own route from the depot.
"""

from __future__ import annotations

from .config import Settings, get_settings
from .geo import distance_matrix
from .schemas import (
    CompareResult,
    Depot,
    OrderedStop,
    RouteMetrics,
    RouteResult,
    Savings,
    SingleRoute,
    Stop,
)

_EPS = 1e-9


def route_distance(
    order: list[int], matrix: list[list[float]], return_to_depot: bool = True
) -> float:
    """Total km of visiting stop nodes ``order`` from depot node 0."""
    if not order:
        return 0.0
    total = matrix[0][order[0]]
    for a, b in zip(order, order[1:]):
        total += matrix[a][b]
    if return_to_depot:
        total += matrix[order[-1]][0]
    return total


def nearest_neighbour_order(
    matrix: list[list[float]],
    stop_nodes: list[int],
    urgent_nodes: set[int] | None = None,
) -> list[int]:
    """Greedy closest-first visiting order starting from depot node 0.

    While any urgent stop is unvisited, only urgent stops are eligible,
    so every urgent stop precedes every standard stop.
    """
    urgent = set(urgent_nodes or set())
    unvisited = set(stop_nodes)
    order: list[int] = []
    current = 0
    while unvisited:
        urgent_left = unvisited & urgent
        candidates = urgent_left if urgent_left else unvisited
        # Deterministic: smallest distance, then lowest node index.
        nxt = min(candidates, key=lambda node: (matrix[current][node], node))
        order.append(nxt)
        unvisited.remove(nxt)
        current = nxt
    return order


def two_opt(
    order: list[int],
    matrix: list[list[float]],
    return_to_depot: bool = True,
    urgent_count: int = 0,
) -> list[int]:
    """Improve ``order`` by segment reversals until locally optimal.

    ``urgent_count`` is the number of leading positions reserved for
    urgent stops; reversals crossing that boundary are skipped so urgent
    stops stay first. The result is never longer than the input.
    """
    best = list(order)
    n = len(best)
    if n < 3:
        return best
    improved = True
    while improved:
        improved = False
        best_gain = _EPS
        best_move: tuple[int, int] | None = None
        for i in range(n - 1):
            prev = best[i - 1] if i > 0 else 0
            for j in range(i + 1, n):
                if i < urgent_count <= j:
                    continue  # would mix urgent and standard stops
                nxt = best[j + 1] if j < n - 1 else (0 if return_to_depot else None)
                removed = matrix[prev][best[i]]
                added = matrix[prev][best[j]]
                if nxt is not None:
                    removed += matrix[best[j]][nxt]
                    added += matrix[best[i]][nxt]
                gain = removed - added
                if gain > best_gain:
                    best_gain = gain
                    best_move = (i, j)
        if best_move is not None:
            i, j = best_move
            best[i : j + 1] = reversed(best[i : j + 1])
            improved = True
    return best


def metrics_for(
    total_km: float, stops_count: int, settings: Settings
) -> RouteMetrics:
    """Time / fuel / cost estimates for a route of ``total_km``."""
    riding_minutes = total_km / settings.avg_speed_kmh * 60
    service_minutes = stops_count * settings.service_minutes_per_stop
    fuel_litres = total_km / settings.vehicle_km_per_litre
    return RouteMetrics(
        stops_count=stops_count,
        total_km=round(total_km, 3),
        est_minutes=round(riding_minutes + service_minutes, 1),
        fuel_litres=round(fuel_litres, 3),
        fuel_cost_pkr=round(fuel_litres * settings.fuel_price_pkr_per_litre, 2),
    )


def _sum_metrics(parts: list[RouteMetrics], settings: Settings) -> RouteMetrics:
    return metrics_for(
        sum(p.total_km for p in parts),
        sum(p.stops_count for p in parts),
        settings,
    )


def _savings(naive: RouteMetrics, optimized: RouteMetrics) -> Savings:
    km_saved = naive.total_km - optimized.total_km
    percent = (km_saved / naive.total_km * 100) if naive.total_km > 0 else 0.0
    return Savings(
        km_saved=round(km_saved, 3),
        percent_km_saved=round(percent, 2),
        minutes_saved=round(naive.est_minutes - optimized.est_minutes, 1),
        fuel_litres_saved=round(naive.fuel_litres - optimized.fuel_litres, 3),
        fuel_cost_saved_pkr=round(
            naive.fuel_cost_pkr - optimized.fuel_cost_pkr, 2
        ),
    )


def _groups(
    matrix: list[list[float]],
    stop_nodes: list[int],
    urgent_nodes: set[int],
    max_stops_per_route: int | None,
) -> list[list[int]]:
    """Split stops into rider groups (one group unless a cap applies)."""
    if max_stops_per_route is None or len(stop_nodes) <= max_stops_per_route:
        return [list(stop_nodes)]
    tour = nearest_neighbour_order(matrix, stop_nodes, urgent_nodes)
    return [
        tour[i : i + max_stops_per_route]
        for i in range(0, len(tour), max_stops_per_route)
    ]


def optimize_route(
    depot: Depot,
    stops: list[Stop],
    settings: Settings | None = None,
    max_stops_per_route: int | None = None,
    return_to_depot: bool = True,
) -> RouteResult:
    """Optimize a delivery day and quantify savings vs input ordering."""
    if not stops:
        raise ValueError("at least one stop is required")
    settings = settings or get_settings()
    points = [(depot.lat, depot.lng)] + [(s.lat, s.lng) for s in stops]
    matrix = distance_matrix(points)
    stop_nodes = list(range(1, len(stops) + 1))
    urgent_nodes = {i + 1 for i, s in enumerate(stops) if s.priority == "urgent"}

    groups = _groups(matrix, stop_nodes, urgent_nodes, max_stops_per_route)

    routes: list[SingleRoute] = []
    for rider, group in enumerate(groups, start=1):
        group_urgent = urgent_nodes & set(group)
        order = nearest_neighbour_order(matrix, group, group_urgent)
        order = two_opt(
            order, matrix, return_to_depot, urgent_count=len(group_urgent)
        )
        ordered: list[OrderedStop] = []
        cumulative = 0.0
        prev = 0
        for seq, node in enumerate(order, start=1):
            leg = matrix[prev][node]
            cumulative += leg
            stop = stops[node - 1]
            ordered.append(
                OrderedStop(
                    sequence=seq,
                    id=stop.id,
                    name=stop.name,
                    lat=stop.lat,
                    lng=stop.lng,
                    priority=stop.priority,
                    time_window_start=stop.time_window_start,
                    time_window_end=stop.time_window_end,
                    leg_km=round(leg, 3),
                    cumulative_km=round(cumulative, 3),
                )
            )
            prev = node
        total_km = route_distance(order, matrix, return_to_depot)
        routes.append(
            SingleRoute(
                rider=rider,
                stops=ordered,
                metrics=metrics_for(total_km, len(order), settings),
            )
        )

    # Naive baseline: same rider split, but each rider works down the
    # input list in the order it was given.
    if max_stops_per_route is None or len(stop_nodes) <= max_stops_per_route:
        naive_groups = [stop_nodes]
    else:
        naive_groups = [
            stop_nodes[i : i + max_stops_per_route]
            for i in range(0, len(stop_nodes), max_stops_per_route)
        ]
    naive_parts = [
        metrics_for(
            route_distance(group, matrix, return_to_depot), len(group), settings
        )
        for group in naive_groups
    ]

    totals = _sum_metrics([r.metrics for r in routes], settings)
    naive_totals = _sum_metrics(naive_parts, settings)
    method = "nearest-neighbour + 2-opt"
    if len(routes) > 1:
        method += f", split across {len(routes)} riders"
    return RouteResult(
        depot=depot,
        method=method,
        return_to_depot=return_to_depot,
        routes=routes,
        totals=totals,
        naive_totals=naive_totals,
        savings=_savings(naive_totals, totals),
    )


def compare_methods(
    depot: Depot,
    stops: list[Stop],
    settings: Settings | None = None,
    return_to_depot: bool = True,
) -> CompareResult:
    """Single-route comparison: naive vs NN vs NN + 2-opt."""
    if not stops:
        raise ValueError("at least one stop is required")
    settings = settings or get_settings()
    points = [(depot.lat, depot.lng)] + [(s.lat, s.lng) for s in stops]
    matrix = distance_matrix(points)
    stop_nodes = list(range(1, len(stops) + 1))
    urgent_nodes = {i + 1 for i, s in enumerate(stops) if s.priority == "urgent"}

    naive_order = list(stop_nodes)
    nn_order = nearest_neighbour_order(matrix, stop_nodes, urgent_nodes)
    opt_order = two_opt(
        nn_order, matrix, return_to_depot, urgent_count=len(urgent_nodes)
    )

    def m(order: list[int]) -> RouteMetrics:
        return metrics_for(
            route_distance(order, matrix, return_to_depot), len(order), settings
        )

    naive, nn, optimized = m(naive_order), m(nn_order), m(opt_order)
    return CompareResult(
        stops_count=len(stops),
        naive=naive,
        nearest_neighbour=nn,
        optimized=optimized,
        savings=_savings(naive, optimized),
    )
