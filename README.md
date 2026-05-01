# Spotter

Spotter is a Django API for planning cost-effective fuel stops on long road trips in the United States.

The API accepts a start and finish location, fetches a driving route from a free routing provider, finds fuel stations near the route using the provided fuel-price CSV, and returns a map-ready route plus an optimized fuel plan. The default vehicle assumptions are a `500` mile tank range and `10` MPG.

## Features

- Django 6 and Django REST Framework API
- Docker setup with PostgreSQL and Redis
- CSV import for provided fuel-price data
- Canonical station normalization by `OPIS Truckstop ID`
- Preprocessed station geocoding so trip requests stay fast
- OpenRouteService and OSRM routing support
- Geocode, route, and full trip response caching
- Fuel stop optimizer that considers price, reachability, route progress, and tank range
- Map-ready GeoJSON route response
- Browser demo UI
- Health, readiness, and OpenAPI schema endpoints

## Requirements Covered

- Accepts start and finish locations within the USA
- Returns route geometry suitable for map rendering
- Returns optimal fuel stops along the route, optimized primarily by fuel cost
- Supports multiple fuel stops for trips longer than the configured tank range
- Calculates total fuel spend assuming configurable MPG, defaulting to `10`
- Uses the provided fuel-price CSV
- Uses a free routing provider
- Avoids repeated external calls through persistent geocode/route caches and a full trip-response cache

## Architecture

```text
core      Shared settings, health checks, middleware, geometry helpers
fuel      CSV import, station models, station geocoding queue, route-station lookup
routing   Geocoding and routing provider clients with persistent caches
trips     API validation, trip planning, fuel optimization, response caching
```

Trip planning flow:

1. Import fuel-price rows into `FuelPriceRecord`.
2. Normalize duplicate rows into canonical `FuelStation` records.
3. Geocode fuel stations before serving trip requests.
4. For a trip request, geocode start and finish locations.
5. Fetch one route from the routing provider.
6. Project geocoded fuel stations onto the route corridor.
7. Select reachable stations and calculate the lowest-cost fueling strategy.
8. Return route GeoJSON, fuel stops, gallons to buy, stop costs, and total fuel spend.

Station geocoding is intentionally separate from trip planning. This keeps the user-facing API from calling the geocoding provider for every station during a request.

## External API Usage

For an uncached trip request with text locations, the normal path is:

```text
1 geocode call for start
1 geocode call for finish
1 routing call for the route
```

For cached requests:

```text
0 external calls
```

The application stores:

- `GeocodeCache` for location lookups
- `RouteCache` for route geometry and distance
- `TripPlanCacheEntry` for complete API responses

## API Endpoints

```text
GET  /                       Browser demo UI
GET  /health/                Lightweight health check
GET  /ready/                 Database/cache readiness check
GET  /api/schema/            OpenAPI schema
POST /api/v1/trips/plan/     Build route and fuel plan
```

## Example Request

```http
POST /api/v1/trips/plan/
Content-Type: application/json
```

```json
{
  "start": "Dallas, TX",
  "finish": "Phoenix, AZ",
  "tank_range_miles": 500,
  "mpg": 10,
  "starting_fuel_percent": 100
}
```

Example response shape:

```json
{
  "start": "Dallas, TX",
  "finish": "Phoenix, AZ",
  "route": {
    "distance_miles": 1085.48,
    "duration_minutes": 988.32,
    "geojson": {}
  },
  "vehicle": {
    "tank_range_miles": 500,
    "mpg": 10,
    "starting_fuel_percent": 100
  },
  "fuel_plan": {
    "total_cost_usd": 173.19,
    "total_gallons": 58.55,
    "total_trip_gallons_required": 108.55,
    "stops": [
      {
        "opis_truckstop_id": 0,
        "name": "Example Station",
        "city": "Example City",
        "state": "TX",
        "price_per_gallon": 2.999,
        "route_mile": 123.45,
        "detour_miles": 1.2,
        "gallons_to_buy": 10.0,
        "cost_usd": 29.99,
        "location": {
          "lat": 32.0,
          "lon": -96.0
        }
      }
    ]
  },
  "meta": {
    "routing_provider": "openrouteservice",
    "geocoding_provider": "openrouteservice",
    "request_cache": "miss"
  }
}
```

## Docker Setup

Copy environment defaults:

```bash
cp .env.docker.example .env
```

If using OpenRouteService, set these values in `.env`:

```env
OPENROUTESERVICE_API_KEY=your-key
ROUTING_PROVIDER=openrouteservice
GEOCODING_PROVIDER=openrouteservice
ENABLE_PROVIDER_FALLBACK=True
```

Do not commit `.env`.

Start dependencies:

```bash
docker compose up --build -d db redis
```

Run migrations:

```bash
docker compose run --rm web python manage.py migrate
```

Place the provided CSV in the project root, then import it:

```bash
cp /path/to/fuel-prices-for-be-assessment.csv .
docker compose run --rm web python manage.py import_fuel_prices /app/fuel-prices-for-be-assessment.csv
```

Geocode enough stations for the main demo corridor:

```bash
docker compose run --rm web python manage.py geocode_stations --states TX,NM,AZ --limit 80 --delay-seconds 1
```

Start the app:

```bash
docker compose run --rm -p 8002:8000 web
```

Open:

```text
http://127.0.0.1:8002/
```

## Local Python Setup

Python `3.12+` is required.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e .
cp .env.example .env
python manage.py migrate
python manage.py import_fuel_prices /path/to/fuel-prices-for-be-assessment.csv
python manage.py geocode_stations --states TX,NM,AZ --limit 80 --delay-seconds 1
python manage.py runserver
```

## Testing

```bash
python manage.py check
python manage.py test
```

With Docker:

```bash
docker compose run --rm web python manage.py check
docker compose run --rm web python manage.py test
```

## Demo Route

The recommended route for validating long-distance fuel planning is:

```json
{
  "start": "Dallas, TX",
  "finish": "Phoenix, AZ",
  "tank_range_miles": 500,
  "mpg": 10,
  "starting_fuel_percent": 100
}
```

With the route corridor geocoded, this returns roughly:

```text
Distance: 1085 miles
Fuel stops: 4
Total fuel cost: $173
```

Short trips under the starting range can legitimately return no fuel stops.

## Notes

- The trip starts with the submitted starting fuel percentage, defaulting to a full tank.
- Fuel spend includes planned purchases at selected fuel stops.
- The provided CSV does not include coordinates, so station geocoding must be run before long-route planning has broad coverage.
- Public routing/geocoding services have rate limits. Use `--delay-seconds` when geocoding larger batches.
- `.env`, local databases, generated static files, virtual environments, and submission-only notes are intentionally ignored by git.
