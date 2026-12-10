"""Sample data: synthetic delivery days and CSV loading.

No real customer addresses are used anywhere. Synthetic stops are
scattered around a Pakistani city centre with realistic area names, so
the optimizer, API, UI and evaluation can all be exercised offline.
"""

from __future__ import annotations

import csv
import math
import random
from pathlib import Path

from .schemas import Depot, Stop

# City centres (lat, lng) used as depots for synthetic days.
CITIES: dict[str, tuple[str, float, float]] = {
    "bahawalpur": ("Bahawalpur Depot", 29.3956, 71.6836),
    "lahore": ("Lahore Depot", 31.5204, 74.3587),
    "karachi": ("Karachi Depot", 24.8608, 67.0011),
    "islamabad": ("Islamabad Depot", 33.7294, 73.0931),
    "faisalabad": ("Faisalabad Depot", 31.4504, 73.1350),
    "multan": ("Multan Depot", 30.1575, 71.5249),
}

# Generic Pakistani neighbourhood / road names for synthetic addresses.
AREAS = [
    "Model Town", "Satellite Town", "Cantt", "Gulberg", "DHA Phase 2",
    "Johar Town", "Wapda Town", "Valencia Town", "Bahria Town",
    "Garden Town", "Muslim Town", "Shadman", "Iqbal Town", "Sabzazar",
    "Township", "Faisal Town", "Green Town", "Shahdara", "Mughalpura",
    "Samanabad", "Chauburji", "Anarkali", "Liberty Market",
    "Cavalry Ground", "Askari", "PCSIR Society", "EME Society",
    "Lake City", "Raiwind Road", "Multan Road", "Ferozepur Road",
    "Canal Road", "GT Road", "Mall Road", "Jail Road",
    "Main Boulevard", "College Road", "Circular Road", "Airport Road",
    "University Chowk",
]

_KM_PER_DEGREE_LAT = 111.32


def generate_delivery_day(
    n_stops: int = 40,
    city: str = "bahawalpur",
    seed: int = 42,
    radius_km: float = 8.0,
    urgent_fraction: float = 0.15,
) -> tuple[Depot, list[Stop]]:
    """Generate one synthetic delivery day around ``city``.

    Stops are scattered uniformly over a disc of ``radius_km`` around the
    depot (sqrt-scaled radius, so density is even), given plausible
    addresses, and a seeded fraction are marked urgent. The input order
    is shuffled — like a real order list, it has nothing to do with
    geography, which is exactly the problem the optimizer solves.
    """
    if city not in CITIES:
        raise ValueError(
            f"unknown city {city!r}; choose from {sorted(CITIES)}"
        )
    if n_stops < 1:
        raise ValueError("n_stops must be at least 1")
    name, depot_lat, depot_lng = CITIES[city]
    depot = Depot(name=name, lat=depot_lat, lng=depot_lng)
    rng = random.Random(seed)
    km_per_degree_lng = _KM_PER_DEGREE_LAT * math.cos(math.radians(depot_lat))

    stops: list[Stop] = []
    for i in range(1, n_stops + 1):
        bearing = rng.uniform(0, 2 * math.pi)
        distance = radius_km * math.sqrt(rng.random())
        d_lat = distance * math.cos(bearing) / _KM_PER_DEGREE_LAT
        d_lng = distance * math.sin(bearing) / km_per_degree_lng
        area = AREAS[rng.randrange(len(AREAS))]
        urgent = rng.random() < urgent_fraction
        window_start = window_end = None
        if rng.random() < 0.3:
            start_hour = rng.choice([9, 10, 11, 12, 14, 15, 16, 17])
            window_start = f"{start_hour:02d}:00"
            window_end = f"{start_hour + 2:02d}:00"
        stops.append(
            Stop(
                id=f"S{i:03d}",
                name=f"House {rng.randint(1, 400)}, {area}",
                lat=round(depot_lat + d_lat, 6),
                lng=round(depot_lng + d_lng, 6),
                priority="urgent" if urgent else "standard",
                time_window_start=window_start,
                time_window_end=window_end,
            )
        )
    rng.shuffle(stops)
    return depot, stops


CSV_FIELDS = [
    "id", "name", "lat", "lng", "priority",
    "time_window_start", "time_window_end",
]


def load_stops_csv(path: str | Path) -> list[Stop]:
    """Load stops from a CSV with ``id,name,lat,lng`` (+ optional columns).

    Raises ``ValueError`` naming the offending line on bad data, so a
    dispatcher can fix the sheet instead of guessing.
    """
    stops: list[Stop] = []
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        missing = {"id", "name", "lat", "lng"} - set(reader.fieldnames or [])
        if missing:
            raise ValueError(
                f"CSV is missing required column(s): {sorted(missing)}"
            )
        for line_no, row in enumerate(reader, start=2):
            try:
                stops.append(
                    Stop(
                        id=(row.get("id") or "").strip(),
                        name=(row.get("name") or "").strip(),
                        lat=float(row["lat"]),
                        lng=float(row["lng"]),
                        priority=(row.get("priority") or "standard").strip()
                        or "standard",
                        time_window_start=(row.get("time_window_start") or "")
                        .strip()
                        or None,
                        time_window_end=(row.get("time_window_end") or "")
                        .strip()
                        or None,
                    )
                )
            except (TypeError, ValueError) as exc:
                raise ValueError(f"bad CSV row at line {line_no}: {exc}") from exc
    if not stops:
        raise ValueError("CSV contains no stops")
    return stops


def write_stops_csv(stops: list[Stop], path: str | Path) -> None:
    """Write stops to ``path`` in the format :func:`load_stops_csv` reads."""
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=CSV_FIELDS)
        writer.writeheader()
        for stop in stops:
            writer.writerow(
                {
                    "id": stop.id,
                    "name": stop.name,
                    "lat": stop.lat,
                    "lng": stop.lng,
                    "priority": stop.priority,
                    "time_window_start": stop.time_window_start or "",
                    "time_window_end": stop.time_window_end or "",
                }
            )
