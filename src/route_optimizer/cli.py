"""Command-line interface for the delivery route optimizer.

Examples
--------
Optimize a synthetic 25-stop day in Bahawalpur (the default)::

    route-optimizer

Optimize stops from a CSV, split across riders at 15 stops each::

    route-optimizer --csv data/delivery_stops_sample.csv --max-stops-per-route 15

Machine-readable output::

    route-optimizer --synthetic 40 --city lahore --json
"""

from __future__ import annotations

import argparse
import json
import sys

from .config import get_settings
from .data import CITIES, generate_delivery_day, load_stops_csv
from .optimizer import optimize_route
from .schemas import Depot, RouteResult


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="route-optimizer",
        description=(
            "Optimize a day of delivery stops (nearest-neighbour + 2-opt) "
            "and report distance, time and fuel saved vs input ordering."
        ),
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--csv",
        metavar="PATH",
        help="CSV of stops with id,name,lat,lng columns",
    )
    source.add_argument(
        "--synthetic",
        type=int,
        metavar="N",
        help="generate a synthetic day with N stops (default: 25)",
    )
    parser.add_argument(
        "--city",
        default="bahawalpur",
        choices=sorted(CITIES),
        help="city for synthetic days / default depot (default: bahawalpur)",
    )
    parser.add_argument("--seed", type=int, default=42, help="synthetic-data seed")
    parser.add_argument(
        "--max-stops-per-route",
        type=int,
        default=None,
        metavar="N",
        help="split the day across riders with at most N stops each",
    )
    parser.add_argument(
        "--no-return",
        action="store_true",
        help="rider does not return to the depot after the last stop",
    )
    parser.add_argument(
        "--json", action="store_true", help="print the full result as JSON"
    )
    return parser


def _format_report(result: RouteResult) -> str:
    lines: list[str] = []
    lines.append(
        f"Depot: {result.depot.name} ({result.depot.lat}, {result.depot.lng})"
    )
    lines.append(f"Method: {result.method}")
    for route in result.routes:
        m = route.metrics
        lines.append("")
        lines.append(
            f"Rider {route.rider} — {m.stops_count} stops, {m.total_km:.1f} km, "
            f"~{m.est_minutes:.0f} min, {m.fuel_litres:.2f} L "
            f"(PKR {m.fuel_cost_pkr:,.0f})"
        )
        for stop in route.stops:
            flag = " [URGENT]" if stop.priority == "urgent" else ""
            window = ""
            if stop.time_window_start and stop.time_window_end:
                window = f" ({stop.time_window_start}-{stop.time_window_end})"
            lines.append(
                f"  {stop.sequence:>3}. {stop.id}  {stop.name}{flag}{window}"
                f"  leg {stop.leg_km:.2f} km, total {stop.cumulative_km:.2f} km"
            )
    t, n, s = result.totals, result.naive_totals, result.savings
    lines.append("")
    lines.append(
        f"Optimized: {t.total_km:.1f} km, ~{t.est_minutes:.0f} min, "
        f"{t.fuel_litres:.2f} L (PKR {t.fuel_cost_pkr:,.0f})"
    )
    lines.append(
        f"Naive input order: {n.total_km:.1f} km, ~{n.est_minutes:.0f} min, "
        f"{n.fuel_litres:.2f} L (PKR {n.fuel_cost_pkr:,.0f})"
    )
    lines.append(
        f"Saved: {s.km_saved:.1f} km ({s.percent_km_saved:.1f}%), "
        f"~{s.minutes_saved:.0f} min, {s.fuel_litres_saved:.2f} L, "
        f"PKR {s.fuel_cost_saved_pkr:,.0f}"
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    settings = get_settings()
    try:
        if args.csv:
            stops = load_stops_csv(args.csv)
            name, lat, lng = CITIES[args.city]
            depot = Depot(name=name, lat=lat, lng=lng)
        else:
            depot, stops = generate_delivery_day(
                n_stops=args.synthetic or 25, city=args.city, seed=args.seed
            )
        result = optimize_route(
            depot=depot,
            stops=stops,
            settings=settings,
            max_stops_per_route=args.max_stops_per_route,
            return_to_depot=not args.no_return,
        )
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result.model_dump(), indent=2))
    else:
        print(_format_report(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
