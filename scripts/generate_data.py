"""Regenerate the synthetic sample dataset ``data/delivery_stops_sample.csv``.

Run from the repository root::

    python scripts/generate_data.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from route_optimizer.data import generate_delivery_day, write_stops_csv  # noqa: E402

OUTPUT = Path(__file__).resolve().parent.parent / "data" / "delivery_stops_sample.csv"


def main() -> None:
    depot, stops = generate_delivery_day(
        n_stops=40, city="bahawalpur", seed=42
    )
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    write_stops_csv(stops, OUTPUT)
    urgent = sum(1 for s in stops if s.priority == "urgent")
    print(
        f"Wrote {len(stops)} stops ({urgent} urgent) around {depot.name} "
        f"to {OUTPUT}"
    )


if __name__ == "__main__":
    main()
