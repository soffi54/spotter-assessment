# Spotter: weather-aware truck routing

React + Django app. Enter origin, destination, departure time and load weight. The app fetches 3 routes, samples the forecast at the truck's ETA every 10/25/50 miles, scores risk, recommends a route, and shows a 0-48 h weather heatmap.

## Stack (no API keys needed)
| Need | Service |
|---|---|
| Geocoding | Nominatim (OpenStreetMap) |
| Routing | OSRM public server (`alternatives=3`, detour waypoints if fewer than 3 come back) |
| Weather | Open-Meteo hourly forecast (wind mph, rain in/hr, snowfall in/hr) |
| Map | MapLibre GL, OSM raster tiles |

## Run locally
```
cd backend && python -m venv ../.venv && ../.venv/Scripts/pip install -r requirements.txt
python manage.py test
python manage.py runserver 127.0.0.1:8000

cd frontend && npm install && npm run dev      # http://127.0.0.1:5173
```
`frontend/.env.development` points the UI at the API (`VITE_API_URL`). In production leave it empty and serve `/api` from the same origin.

## Where the logic lives (`backend/trips/`)
- `risk.py`: threshold tables, load overrides, worst-of-three. Boundary tests in `tests.py`.
- `sampling.py`: checkpoints along the polyline, ETA from per-segment OSRM durations.
- `weather.py`: batched, cached Open-Meteo client.
- `recommend.py`: per-route miles by level, mileage-weighted average risk, ranking.
- `service.py`: ties it together and builds the heatmap.

## Assumptions
- Each checkpoint represents the miles up to the next checkpoint. The destination represents 0 miles.
- Overall risk at a checkpoint is the worst of wind, rain, snow and the load override.
- Table edges: wind uses `<` on the upper bound (35 mph is High). Rain and snow upper bounds are inclusive (0.25 in/hr is Moderate, 1.00 is Severe), per the table's `>1.00` / `>3.0` No Travel wording.
- Snow is Open-Meteo `snowfall` converted to inches of snow per hour (not water equivalent). Rain is `rain + showers`. Wind is sustained 10 m wind, not gusts.
- Ranking is lexicographic: No Travel avoided (unless every route has it), then fewest Severe miles, fewest High miles, lowest average risk, shortest duration.
- Forecast is hourly; ETAs beyond the 7-day window clamp to the last hour and are flagged in the popup.
- OSRM's public server only has a car profile. Routes are not truck-restricted. Swap `routing.py` for OpenRouteService `driving-hgv` if needed.
- Heatmap: the API returns the risk level for each corridor point for 49 hours in the plan response, so the slider just swaps data in the browser with no further requests. Points are the route checkpoints, so a smaller interval gives a denser heatmap.
- Public demo services (Nominatim, OSRM) have fair-use limits. Fine for a demo, not for production.
