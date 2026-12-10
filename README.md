# 🛵 AI Delivery Route Optimizer — Pakistan

![CI](https://github.com/httpstalha/ai-delivery-route-optimizer-pakistan/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

A **last-mile delivery route optimizer** for Pakistani courier riders and
small logistics firms. Give it a depot and the day's delivery stops
(latitude/longitude, optional urgent priority and time window) and it
returns the optimized visiting order — built with **nearest-neighbour
construction + 2-opt improvement**, pure Python, no heavy dependencies —
together with the distance, time and fuel **saved versus visiting stops
in the order the list arrived**. Multi-rider days are split
automatically, urgent parcels are sequenced first, and every estimate is
priced in PKR using your local petrol price and bike fuel economy.

> ⚠️ **Synthetic data only.** The bundled sample stops and the evaluation
> are generated in code around Pakistani city centres — no real customer
> addresses are used anywhere. Distances are straight-line (haversine),
> not road-network distances. See [Limitations](#limitations).

## Table of contents

- [The problem](#the-problem)
- [Features](#features)
- [How it works](#how-it-works)
- [Quickstart](#quickstart)
- [API usage](#api-usage)
- [CLI usage](#cli-usage)
- [Evaluation results](#evaluation-results)
- [Project structure](#project-structure)
- [Configuration](#configuration)
- [Limitations](#limitations)
- [Author](#author)

## The problem

Every morning, courier riders across Pakistan — TCS, Leopards, PostEx,
Bykea-style fleets and hundreds of small local delivery businesses — are
handed a list of 30–60 parcels and left to work out the order themselves.
The list arrives in booking order, which has nothing to do with
geography: a parcel for Satellite Town sits between two for the Cantt,
and the rider criss-crosses the city all day. With petrol prices where
they are, every wasted kilometre is margin burned — and every wasted
hour is a late delivery, a failed first attempt, or a parcel carried
back to the depot.

Experienced riders partly compensate from local knowledge, but that
knowledge walks out the door when a rider leaves, and it does not scale
to a new rider, a new area, or a peak-season surge. This project turns
the morning list into an optimized sequence in milliseconds, splits it
across riders when the day is too big for one bike, puts urgent parcels
first, and — just as importantly for a small firm watching costs — puts
a rupee figure on what the optimization saved.

## Features

| Feature | Description |
|---|---|
| 🧭 Route optimization | Nearest-neighbour construction + 2-opt improvement; deterministic — same input, same route, every time |
| 📉 Savings report | Distance, minutes, fuel litres and PKR saved versus naive input ordering, on every result |
| 🚨 Urgent-first sequencing | `priority: "urgent"` stops are always sequenced before standard stops, and 2-opt never breaks that guarantee |
| 🛵 Multi-rider splitting | `max_stops_per_route` chunks the day into rider-sized routes, keeping neighbouring stops together |
| ⛽ PKR fuel costing | Configurable petrol price (PKR/litre), bike economy (km/litre), city speed and per-stop service time |
| 🌐 REST API | FastAPI service: `/health`, `/optimize`, `/compare`, `/demo` with Pydantic validation |
| 🖥️ Dispatcher UI | Streamlit app with a route map (depot, numbered stops, per-rider colours) and savings metrics |
| ⌨️ CLI | Optimize a CSV of stops or a synthetic day; human report or `--json` |
| 🧪 Synthetic data engine | Seeded delivery days around Bahawalpur, Lahore, Karachi, Islamabad, Faisalabad and Multan with realistic area names |
| 📊 Offline evaluation | `eval/run_eval.py` simulates 30 delivery days and compares naive vs NN vs NN + 2-opt, writing `eval/results.json` |
| 🐳 Docker ready | `Dockerfile` + `docker-compose.yml` for API and UI services |
| ✅ Tested | 65 pytest tests across geo, optimizer, data, API and CLI |
| 🪶 Lightweight | Pure-Python core — no numpy/pandas/scikit-learn; haversine math and the optimizer are hand-written |

## How it works

```mermaid
flowchart LR
    A["Depot + delivery stops<br/>lat/lng, priority,<br/>time window"] --> B["Distance matrix<br/>haversine km between<br/>every pair of points"]
    B --> C["Nearest neighbour<br/>ride to the closest<br/>unvisited stop<br/>urgent stops first"]
    C --> D["2-opt improvement<br/>reverse any segment<br/>that shortens the route<br/>until none does"]
    D --> E["Optimized route<br/>visiting order, leg km,<br/>cumulative km"]
    B --> F["Naive baseline<br/>stops in input order,<br/>same rider split"]
    E --> G["Metrics + savings<br/>km, minutes, fuel litres,<br/>PKR saved vs naive"]
    F --> G
```

1. **Distance matrix.** Haversine (great-circle) distances between the
   depot and every stop, and between every pair of stops.
2. **Nearest neighbour.** From the depot, repeatedly ride to the closest
   unvisited stop. While any urgent stop remains, only urgent stops are
   eligible, so express parcels always come first. This is fast and
   decent, but greedy early choices can strand a far stop for one
   expensive final leg.
3. **2-opt.** Repeatedly look for two legs whose crossing wastes
   distance and reverse the segment between them whenever that shortens
   the route, until no improving reversal exists. 2-opt never makes a
   route worse, so NN + 2-opt is always at least as good as NN alone —
   in the evaluation below it removes a further ~13% of the NN distance.
   Reversals never cross the urgent/standard boundary.
4. **Multi-rider days.** With `max_stops_per_route` set, a full
   nearest-neighbour tour is chunked into rider-sized groups
   (geographically neighbouring stops stay together, urgent stops land
   on the first rider) and each group is optimized as its own route.
5. **Honest accounting.** The naive baseline uses the same rider split
   but visits each group in input order, so the savings figure isolates
   exactly what sequencing bought: kilometres, minutes (riding at your
   configured city speed plus per-stop service time), fuel litres and
   PKR at your configured petrol price.

## Quickstart

```bash
git clone https://github.com/httpstalha/ai-delivery-route-optimizer-pakistan.git
cd ai-delivery-route-optimizer-pakistan
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Run the tests (65 tests)
python -m pytest -q

# Run the offline evaluation (30 simulated delivery days)
python eval/run_eval.py

# Start the API  →  http://localhost:8000/docs
PYTHONPATH=src uvicorn route_optimizer.api:app --port 8000

# Or the dispatcher UI  →  http://localhost:8501
streamlit run app.py

# Or optimize the bundled sample day from the CLI
PYTHONPATH=src python -m route_optimizer.cli --csv data/delivery_stops_sample.csv
```

With Docker:

```bash
docker compose up --build
# API → http://localhost:8000/docs   UI → http://localhost:8501
```

## API usage

### Optimize a route — `POST /optimize`

```bash
curl -X POST http://localhost:8000/optimize \
  -H "Content-Type: application/json" \
  -d '{
    "depot": {"name": "Bahawalpur Depot", "lat": 29.3956, "lng": 71.6836},
    "stops": [
      {"id": "S001", "name": "House 12, Model Town", "lat": 29.4102, "lng": 71.7015},
      {"id": "S002", "name": "House 45, Satellite Town", "lat": 29.3710, "lng": 71.6602, "priority": "urgent"},
      {"id": "S003", "name": "Shop 3, Circular Road", "lat": 29.3990, "lng": 71.6720},
      {"id": "S004", "name": "House 8, Cantt", "lat": 29.3805, "lng": 71.7108}
    ]
  }'
```

Response (abridged — the urgent stop is sequenced first even though it
arrived second in the list):

```json
{
  "depot": {"name": "Bahawalpur Depot", "lat": 29.3956, "lng": 71.6836},
  "method": "nearest-neighbour + 2-opt",
  "return_to_depot": true,
  "routes": [
    {
      "rider": 1,
      "stops": [
        {"sequence": 1, "id": "S002", "name": "House 45, Satellite Town",
         "priority": "urgent", "leg_km": 3.553, "cumulative_km": 3.553},
        {"sequence": 2, "id": "S004", "name": "House 8, Cantt",
         "priority": "standard", "leg_km": 5.016, "cumulative_km": 8.568},
        {"sequence": 3, "id": "S001", "name": "House 12, Model Town",
         "priority": "standard", "leg_km": 3.423, "cumulative_km": 11.992},
        {"sequence": 4, "id": "S003", "name": "Shop 3, Circular Road",
         "priority": "standard", "leg_km": 3.117, "cumulative_km": 15.109}
      ],
      "metrics": {"stops_count": 4, "total_km": 16.294,
                  "est_minutes": 55.1, "fuel_litres": 0.466,
                  "fuel_cost_pkr": 130.36}
    }
  ],
  "totals": {"stops_count": 4, "total_km": 16.294, "est_minutes": 55.1,
             "fuel_litres": 0.466, "fuel_cost_pkr": 130.35},
  "naive_totals": {"stops_count": 4, "total_km": 19.019,
                   "est_minutes": 61.6, "fuel_litres": 0.543,
                   "fuel_cost_pkr": 152.15},
  "savings": {"km_saved": 2.725, "percent_km_saved": 14.33,
              "minutes_saved": 6.5, "fuel_litres_saved": 0.077,
              "fuel_cost_saved_pkr": 21.8}
}
```

Optional request fields: `max_stops_per_route` (split across riders) and
`return_to_depot: false` (rider ends at the last stop). The depot may be
omitted — it defaults to Bahawalpur city centre.

### Other endpoints

| Endpoint | Description |
|---|---|
| `GET /health` | Liveness check + version |
| `POST /compare` | Naive vs nearest-neighbour vs NN + 2-opt metrics for one route |
| `GET /demo?city=lahore&n_stops=25&seed=42` | Optimize a synthetic delivery day — no input needed |

Invalid input (empty stop list, out-of-range coordinates, duplicate stop
ids, malformed time windows) returns HTTP 422 with field-level detail.

## CLI usage

```bash
# Synthetic 25-stop day in Bahawalpur (default)
PYTHONPATH=src python -m route_optimizer.cli

# A bigger day in Lahore, split across riders, machine-readable output
PYTHONPATH=src python -m route_optimizer.cli --synthetic 40 --city lahore \
    --max-stops-per-route 15 --json

# Real stops from CSV (id,name,lat,lng[,priority,time_window_start,time_window_end])
PYTHONPATH=src python -m route_optimizer.cli \
    --csv data/delivery_stops_sample.csv --max-stops-per-route 20

# Regenerate the synthetic sample dataset
python scripts/generate_data.py
```

Installed as a package (`pip install .`), the same CLI is available as
`route-optimizer`. Sample tail of the CSV run above (40 stops, 2 riders):

```text
Optimized: 111.8 km, ~428 min, 3.19 L (PKR 894)
Naive input order: 284.5 km, ~843 min, 8.13 L (PKR 2,276)
Saved: 172.8 km (60.7%), ~415 min, 4.94 L, PKR 1,382
```

## Evaluation results

`eval/run_eval.py` simulates **30 synthetic delivery days** (35 stops
each, rotating Bahawalpur / Lahore / Karachi, fresh seed per day, stops
scattered within 8 km of the depot, all standard priority so the
comparison is purely about sequencing). Defaults: petrol PKR 280/litre,
25 km/h city speed, 35 km/litre, 4 service minutes per stop.

| Method | Avg km/day | Avg min/day | Avg fuel PKR/day | Saved vs naive |
|---|---:|---:|---:|---:|
| Naive input order | 250.5 | 741 | 2,004 | — |
| Nearest neighbour | 81.2 | 335 | 650 | 67.6% |
| **NN + 2-opt** | **70.4** | **309** | **563** | **71.9%** |

Optimized routing beat naive ordering on **30/30 days**; the best single
day saved **77.2%** of distance. 2-opt alone removed a further ~13% of
the nearest-neighbour distance (81.2 → 70.4 km/day), which is why the
improvement step matters and not just the greedy construction.

Read the headline honestly: the baseline is a geographically *unsorted*
list — booking order — which is how the day's parcels actually arrive at
many small firms. An experienced rider sequencing from local knowledge
already recovers part of that gap, so savings versus a good rider will
be smaller than 71.9%. The saving versus a new rider, a new area, or a
printed list followed top-to-bottom is the real one. Full numbers are
written to `eval/results.json` on each run.

## Project structure

```text
ai-delivery-route-optimizer-pakistan/
├── src/route_optimizer/
│   ├── geo.py          # haversine distance + distance matrix
│   ├── optimizer.py    # nearest neighbour, 2-opt, metrics, savings, splitting
│   ├── schemas.py      # Pydantic Depot / Stop / request / result models
│   ├── data.py         # synthetic delivery days + CSV load/write
│   ├── config.py       # env-based settings (fuel price, speed, economy…)
│   ├── api.py          # FastAPI app (/health, /optimize, /compare, /demo)
│   └── cli.py          # command-line interface
├── app.py              # Streamlit dispatcher UI with SVG route map
├── data/
│   └── delivery_stops_sample.csv   # 40 synthetic Bahawalpur stops
├── scripts/generate_data.py        # regenerate the sample dataset
├── eval/run_eval.py                # 30-day naive vs NN vs NN+2-opt simulation
├── tests/              # 65 tests: geo, optimizer, data, API, CLI
├── Dockerfile / docker-compose.yml
└── pyproject.toml / requirements.txt / .env.example
```

## Configuration

Every setting has a working default; override via environment variables
(see `.env.example`).

| Variable | Default | Meaning |
|---|---:|---|
| `FUEL_PRICE_PKR` | `280` | Petrol price, PKR per litre — set to the current pump price |
| `AVG_SPEED_KMH` | `25` | Average riding speed in city traffic |
| `VEHICLE_KM_PER_LITRE` | `35` | Bike fuel economy (km/litre) |
| `SERVICE_MINUTES_PER_STOP` | `4` | Parking + handover + cash collection per stop |
| `RANDOM_SEED` | `42` | Seed for synthetic delivery-day generation |
| `API_HOST` / `API_PORT` | `0.0.0.0` / `8000` | API bind settings for Docker/uvicorn |

## Limitations

- **Straight-line distances.** Haversine distance is not road distance:
  rivers, railway lines, one-ways and gated societies make real legs
  longer. It is consistent for *comparing* orderings, which is what an
  optimizer needs, but treat absolute km/minutes as estimates. A
  production version would call a routing engine (OSRM / Google Routes)
  for the distance matrix — the optimizer itself would not change.
- **Traffic is not modelled.** One average city speed is used; peak-hour
  congestion on specific corridors is ignored.
- **Time windows are carried, not enforced.** They are validated and
  returned for the rider's reference, but the optimizer does not yet
  guarantee arrival inside the window (that is a VRPTW extension).
- **Urgent-first costs distance.** Sequencing urgent parcels first is a
  service-level choice; the savings figure includes that cost honestly
  rather than hiding it.
- **Synthetic evaluation.** Stops are uniformly scattered discs around a
  city centre, not real order patterns (which cluster along main roads
  and commercial areas). Re-run the evaluation on real, consented order
  data before quoting savings to anyone.
- **One depot, identical riders.** No vehicle capacity (parcel size /
  weight), no rider skill or area-familiarity modelling, no re-planning
  when a delivery fails or a new order arrives mid-route.

## Author

**Muhammad Talha Mazhar** — Bahawalpur, Pakistan.
Building AI & automation projects with Python:
[github.com/httpstalha](https://github.com/httpstalha)

Part of a daily series of end-to-end AI/ML projects solving real market
problems. Licensed under the [MIT License](LICENSE).
