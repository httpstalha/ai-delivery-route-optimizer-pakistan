"""Streamlit UI for the delivery route optimizer.

Run from the repository root::

    streamlit run app.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import streamlit as st  # noqa: E402

from route_optimizer.config import Settings  # noqa: E402
from route_optimizer.data import CITIES, generate_delivery_day  # noqa: E402
from route_optimizer.optimizer import optimize_route  # noqa: E402
from route_optimizer.schemas import RouteResult  # noqa: E402

RIDER_COLOURS = ["#2563eb", "#dc2626", "#059669", "#d97706", "#7c3aed", "#db2777"]


def route_svg(result: RouteResult, width: int = 720, height: int = 520) -> str:
    """Render depot + stops + route lines as a dependency-free SVG plot."""
    points = [(result.depot.lat, result.depot.lng)]
    for route in result.routes:
        points += [(s.lat, s.lng) for s in route.stops]
    lats = [p[0] for p in points]
    lngs = [p[1] for p in points]
    pad = 36
    lat_span = max(max(lats) - min(lats), 1e-6)
    lng_span = max(max(lngs) - min(lngs), 1e-6)

    def xy(lat: float, lng: float) -> tuple[float, float]:
        x = pad + (lng - min(lngs)) / lng_span * (width - 2 * pad)
        y = height - pad - (lat - min(lats)) / lat_span * (height - 2 * pad)
        return x, y

    parts = [
        f'<svg viewBox="0 0 {width} {height}" width="100%" '
        f'xmlns="http://www.w3.org/2000/svg" role="img" '
        f'aria-label="Optimized delivery route map">',
        f'<rect width="{width}" height="{height}" rx="10" fill="#f8fafc"/>',
    ]
    depot_x, depot_y = xy(result.depot.lat, result.depot.lng)
    for route in result.routes:
        colour = RIDER_COLOURS[(route.rider - 1) % len(RIDER_COLOURS)]
        coords = [(depot_x, depot_y)] + [xy(s.lat, s.lng) for s in route.stops]
        if result.return_to_depot:
            coords.append((depot_x, depot_y))
        polyline = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
        parts.append(
            f'<polyline points="{polyline}" fill="none" stroke="{colour}" '
            f'stroke-width="2" stroke-opacity="0.65"/>'
        )
        for stop in route.stops:
            x, y = xy(stop.lat, stop.lng)
            fill = "#f59e0b" if stop.priority == "urgent" else colour
            parts.append(
                f'<circle cx="{x:.1f}" cy="{y:.1f}" r="10" fill="{fill}"/>'
                f'<text x="{x:.1f}" y="{y + 3.5:.1f}" text-anchor="middle" '
                f'font-size="9" font-weight="bold" fill="white">'
                f"{stop.sequence}</text>"
            )
    parts.append(
        f'<rect x="{depot_x - 9:.1f}" y="{depot_y - 9:.1f}" width="18" '
        f'height="18" rx="3" fill="#111827"/>'
        f'<text x="{depot_x:.1f}" y="{depot_y + 3.5:.1f}" text-anchor="middle" '
        f'font-size="10" font-weight="bold" fill="white">D</text>'
    )
    parts.append("</svg>")
    return "".join(parts)


def main() -> None:
    st.set_page_config(page_title="Delivery Route Optimizer — Pakistan",
                       page_icon="🛵", layout="wide")
    st.title("🛵 AI Delivery Route Optimizer — Pakistan")
    st.caption(
        "Nearest-neighbour + 2-opt sequencing for courier riders. "
        "Synthetic stops only — no real customer addresses."
    )

    with st.sidebar:
        st.header("Delivery day")
        city = st.selectbox("City", sorted(CITIES), index=sorted(CITIES).index("bahawalpur"))
        n_stops = st.slider("Stops", 5, 80, 25)
        seed = st.number_input("Seed", value=42, step=1)
        urgent_pct = st.slider("Urgent stops (%)", 0, 50, 15)
        split = st.checkbox("Split across riders")
        max_per_route = (
            st.slider("Max stops per rider", 5, 40, 15) if split else None
        )
        st.header("Vehicle & fuel")
        fuel_price = st.number_input("Petrol price (PKR/litre)", value=280.0, min_value=1.0)
        speed = st.number_input("Average speed (km/h)", value=25.0, min_value=1.0)
        km_per_litre = st.number_input("Fuel economy (km/litre)", value=35.0, min_value=1.0)
        service_min = st.number_input("Minutes per stop", value=4.0, min_value=0.0)

    depot, stops = generate_delivery_day(
        n_stops=n_stops, city=city, seed=int(seed),
        urgent_fraction=urgent_pct / 100,
    )
    settings = Settings(
        fuel_price_pkr_per_litre=fuel_price,
        avg_speed_kmh=speed,
        vehicle_km_per_litre=km_per_litre,
        service_minutes_per_stop=service_min,
    )
    result = optimize_route(
        depot, stops, settings=settings, max_stops_per_route=max_per_route
    )

    t, s = result.totals, result.savings
    cols = st.columns(4)
    cols[0].metric("Optimized distance", f"{t.total_km:.1f} km",
                   delta=f"-{s.km_saved:.1f} km vs naive", delta_color="inverse")
    cols[1].metric("Estimated time", f"{t.est_minutes / 60:.1f} h",
                   delta=f"-{s.minutes_saved:.0f} min", delta_color="inverse")
    cols[2].metric("Fuel cost", f"PKR {t.fuel_cost_pkr:,.0f}",
                   delta=f"-PKR {s.fuel_cost_saved_pkr:,.0f}", delta_color="inverse")
    cols[3].metric("Distance saved", f"{s.percent_km_saved:.1f}%")

    st.markdown(route_svg(result), unsafe_allow_html=True)
    st.caption("D = depot · numbered circles = visiting order · amber = urgent stop")

    for route in result.routes:
        st.subheader(
            f"Rider {route.rider} — {route.metrics.stops_count} stops, "
            f"{route.metrics.total_km:.1f} km"
        )
        st.dataframe(
            [
                {
                    "#": stop.sequence,
                    "ID": stop.id,
                    "Address": stop.name,
                    "Priority": stop.priority,
                    "Window": (
                        f"{stop.time_window_start}-{stop.time_window_end}"
                        if stop.time_window_start
                        else "—"
                    ),
                    "Leg (km)": stop.leg_km,
                    "Cumulative (km)": stop.cumulative_km,
                }
                for stop in route.stops
            ],
            use_container_width=True,
            hide_index=True,
        )


if __name__ == "__main__":
    main()
