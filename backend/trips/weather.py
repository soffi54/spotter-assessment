"""Open-Meteo hourly forecast client (free, no API key)."""
import time
from datetime import datetime, timezone

import requests

URL = "https://api.open-meteo.com/v1/forecast"
CHUNK = 50          # locations per request
CACHE_TTL_S = 1800  # forecasts update hourly; 30 min is plenty
_cache: dict = {}


def grid_key(lat: float, lon: float):
    """Open-Meteo's native grid is ~11 km, so 0.1 degrees loses nothing and
    lets checkpoints from different routes share one forecast."""
    return (round(lat, 1), round(lon, 1))


def _num(v):
    return 0.0 if v is None else float(v)


def _parse(item):
    h = item["hourly"]
    t0 = datetime.fromisoformat(h["time"][0]).replace(tzinfo=timezone.utc)
    rain = [_num(a) + _num(b) for a, b in zip(h["rain"], h["showers"])]
    return {
        "t0": t0,
        "wind": [_num(x) for x in h["wind_speed_10m"]],  # mph
        "rain": rain,                                     # in/hr
        "snow": [_num(x) for x in h["snowfall"]],         # in/hr of snow
    }


def _fetch_chunk(keys):
    params = {
        "latitude": ",".join(str(k[0]) for k in keys),
        "longitude": ",".join(str(k[1]) for k in keys),
        "hourly": "wind_speed_10m,rain,showers,snowfall",
        "wind_speed_unit": "mph",
        "precipitation_unit": "inch",
        "timezone": "UTC",
        "past_days": 1,
        "forecast_days": 7,
    }
    for attempt in range(3):
        r = requests.get(URL, params=params, timeout=30)
        if r.status_code == 200:
            data = r.json()
            return [data] if isinstance(data, dict) else data
        if r.status_code in (429, 500, 502, 503, 504) and attempt < 2:
            time.sleep(1.5 * (attempt + 1))
            continue
        r.raise_for_status()


def fetch_many(points):
    """points: iterable of (lat, lon). Returns {grid_key: forecast}."""
    keys = list(dict.fromkeys(grid_key(la, lo) for la, lo in points))
    now = time.time()
    missing = [k for k in keys if k not in _cache or now - _cache[k][0] > CACHE_TTL_S]
    for i in range(0, len(missing), CHUNK):
        chunk = missing[i:i + CHUNK]
        for k, item in zip(chunk, _fetch_chunk(chunk)):
            _cache[k] = (now, _parse(item))
    return {k: _cache[k][1] for k in keys}


def at(forecast, when: datetime):
    """Forecast at the hour containing `when`. Returns (wind, rain, snow, in_range).
    Times beyond the forecast window clamp to the last hour and flag in_range=False."""
    idx = int((when - forecast["t0"]).total_seconds() // 3600)
    n = len(forecast["wind"])
    in_range = 0 <= idx < n
    idx = min(max(idx, 0), n - 1)
    return forecast["wind"][idx], forecast["rain"][idx], forecast["snow"][idx], in_range
