"""Offline evaluation: naive vs nearest-neighbour vs NN + 2-opt.

Simulates 30 synthetic delivery days (35 stops each, rotating across
Bahawalpur, Lahore and Karachi, fresh seed per day) and compares the
three orderings on distance, time and fuel cost. Stops are all standard
priority here so the comparison is purely about sequencing quality;
urgent-first sequencing is covered by the unit tests. Results are
printed and written to ``eval/results.json``.

Run from the repository root::

    python eval/run_eval.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from route_optimizer.config import Settings  # noqa: E402
from route_optimizer.data import generate_delivery_day  # noqa: E402
from route_optimizer.optimizer import compare_methods  # noqa: E402

N_DAYS = 30
N_STOPS = 35
CITIES = ["bahawalpur", "lahore", "karachi"]
BASE_SEED = 1000


def main() -> None:
    settings = Settings()
    totals = {
        "naive": {"km": 0.0, "minutes": 0.0, "fuel_cost_pkr": 0.0},
        "nearest_neighbour": {"km": 0.0, "minutes": 0.0, "fuel_cost_pkr": 0.0},
        "optimized": {"km": 0.0, "minutes": 0.0, "fuel_cost_pkr": 0.0},
    }
    days_optimized_beats_naive = 0
    best_percent_saved = 0.0

    for day in range(N_DAYS):
        city = CITIES[day % len(CITIES)]
        depot, stops = generate_delivery_day(
            n_stops=N_STOPS, city=city, seed=BASE_SEED + day,
            urgent_fraction=0.0,
        )
        result = compare_methods(depot, stops, settings=settings)
        for key, metrics in (
            ("naive", result.naive),
            ("nearest_neighbour", result.nearest_neighbour),
            ("optimized", result.optimized),
        ):
            totals[key]["km"] += metrics.total_km
            totals[key]["minutes"] += metrics.est_minutes
            totals[key]["fuel_cost_pkr"] += metrics.fuel_cost_pkr
        if result.optimized.total_km < result.naive.total_km:
            days_optimized_beats_naive += 1
        best_percent_saved = max(
            best_percent_saved, result.savings.percent_km_saved
        )

    averages = {
        key: {metric: round(value / N_DAYS, 2) for metric, value in vals.items()}
        for key, vals in totals.items()
    }
    naive_km = averages["naive"]["km"]
    nn_percent = round(
        (naive_km - averages["nearest_neighbour"]["km"]) / naive_km * 100, 2
    )
    opt_percent = round(
        (naive_km - averages["optimized"]["km"]) / naive_km * 100, 2
    )

    summary = {
        "n_days": N_DAYS,
        "n_stops_per_day": N_STOPS,
        "cities": CITIES,
        "settings": {
            "fuel_price_pkr_per_litre": settings.fuel_price_pkr_per_litre,
            "avg_speed_kmh": settings.avg_speed_kmh,
            "vehicle_km_per_litre": settings.vehicle_km_per_litre,
            "service_minutes_per_stop": settings.service_minutes_per_stop,
        },
        "average_per_day": averages,
        "percent_km_saved_vs_naive": {
            "nearest_neighbour": nn_percent,
            "optimized_nn_plus_2opt": opt_percent,
        },
        "days_optimized_beats_naive": days_optimized_beats_naive,
        "best_single_day_percent_saved": best_percent_saved,
    }

    out_path = Path(__file__).resolve().parent / "results.json"
    out_path.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    print(f"Simulated {N_DAYS} delivery days x {N_STOPS} stops "
          f"({', '.join(CITIES)})")
    print(f"{'Method':<22}{'Avg km/day':>12}{'Avg min/day':>13}"
          f"{'Avg fuel PKR/day':>18}{'Saved vs naive':>16}")
    for label, key, pct in (
        ("Naive input order", "naive", "—"),
        ("Nearest neighbour", "nearest_neighbour", f"{nn_percent:.1f}%"),
        ("NN + 2-opt", "optimized", f"{opt_percent:.1f}%"),
    ):
        a = averages[key]
        print(f"{label:<22}{a['km']:>12.1f}{a['minutes']:>13.0f}"
              f"{a['fuel_cost_pkr']:>18,.0f}{pct:>16}")
    print(f"Optimized beat naive on {days_optimized_beats_naive}/{N_DAYS} days; "
          f"best single day saved {best_percent_saved:.1f}%.")
    print(f"Results written to {out_path}")


if __name__ == "__main__":
    main()
