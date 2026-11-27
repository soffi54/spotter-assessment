"""Orchestrates routing, sampling, weather, risk and recommendation."""
from datetime import datetime, timedelta, timezone

from . import recommend, risk, routing, sampling, weather

HEAT_HOURS = 49  # forecast slider: now + 0..48 h
MAX_GEOMETRY_POINTS = 1500


def _decimate(coords, dist):
    n = len(coords)
    stride = max(1, n // MAX_GEOMETRY_POINTS)
    idx = list(range(0, n, stride))
    if idx[-1] != n - 1:
        idx.append(n - 1)
    return [coords[i] for i in idx], [dist[i] for i in idx]


def _colored_segments(coords, dist, checkpoints):
    """Cut the polyline at checkpoint boundaries; each piece takes its checkpoint's level."""
    segs = []
    for cp in checkpoints[:-1]:
        start_m = cp["mile"] * sampling.M_PER_MILE
        end_m = (cp["mile"] + cp["segment_miles"]) * sampling.M_PER_MILE
        pts = [[cp["lon"], cp["lat"]]]
        pts += [c for c, d in zip(coords, dist) if start_m < d < end_m]
        nxt = checkpoints[cp["index"] + 1]
        pts.append([nxt["lon"], nxt["lat"]])
        segs.append({"level": cp["level"], "coords": pts})
    return segs


def plan(origin, dest, departure: datetime, load_lbs: float, interval_miles: int):
    """origin/dest: dicts with lat, lon. departure: timezone-aware datetime."""
    found = routing.routes((origin["lon"], origin["lat"]), (dest["lon"], dest["lat"]))

    # 1. Sample checkpoints on every route.
    for r in found:
        dist, dur = sampling.cumulative(r["coords"], r["duration_s"], r["seg_durations"])
        r["_dist"] = dist
        r["checkpoints"] = sampling.sample_checkpoints(r["coords"], dist, dur, interval_miles)

    # 2. One batched forecast fetch for every unique grid cell.
    all_points = [(c["lat"], c["lon"]) for r in found for c in r["checkpoints"]]
    forecasts = weather.fetch_many(all_points)

    # 3. Assess each checkpoint at the truck's own ETA.
    for r in found:
        for c in r["checkpoints"]:
            eta = departure + timedelta(seconds=c["eta_offset_s"])
            wind, rain, snow, in_range = weather.at(forecasts[weather.grid_key(c["lat"], c["lon"])], eta)
            c.update(risk.assess(wind, rain, snow, load_lbs))
            c.update({
                "eta": eta.isoformat(),
                "wind_mph": round(wind, 1),
                "rain_in_hr": round(rain, 3),
                "snow_in_hr": round(snow, 2),
                "forecast_in_range": in_range,
            })
        r["summary"] = recommend.summarize(r["checkpoints"])

    # 4. Rank, then shape the response.
    ordered = recommend.rank(found)
    out_routes = []
    for r in ordered:
        coords, dist = _decimate(r["coords"], r["_dist"])
        out_routes.append({
            "name": r["name"],
            "rank": r["rank"],
            "recommended": r["recommended"],
            "distance_miles": round(r["distance_m"] / sampling.M_PER_MILE, 1),
            "duration_s": round(r["duration_s"]),
            "arrival": (departure + timedelta(seconds=r["duration_s"])).isoformat(),
            "summary": r["summary"],
            "checkpoints": r["checkpoints"],
            "segments": _colored_segments(coords, dist, r["checkpoints"]),
        })

    return {
        "origin": origin,
        "destination": dest,
        "departure": departure.isoformat(),
        "load_lbs": load_lbs,
        "interval_miles": interval_miles,
        "routes": out_routes,
        "heatmap": build_heatmap(ordered, forecasts, load_lbs),
        "recommendation": recommendation_text(out_routes),
    }


def build_heatmap(routes, forecasts, load_lbs):
    """Risk level for every corridor point at each of the next 0..48 hours.
    The browser only swaps which hour it paints, so the slider needs no requests."""
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    seen = {}
    for r in routes:
        for c in r["checkpoints"]:
            seen.setdefault(weather.grid_key(c["lat"], c["lon"]), (c["lat"], c["lon"]))
    points = []
    for key, (lat, lon) in seen.items():
        f = forecasts[key]
        levels = []
        for h in range(HEAT_HOURS):
            w, ra, sn, _ = weather.at(f, start + timedelta(hours=h))
            levels.append(risk.assess(w, ra, sn, load_lbs)["level"])
        points.append({"lat": round(lat, 4), "lon": round(lon, 4), "levels": levels})
    return {"start": start.isoformat(), "hours": HEAT_HOURS, "points": points}


def recommendation_text(routes):
    best = routes[0]
    s = best["summary"]
    if len(routes) == 1:
        return f"Only one route was available: {best['name']}."
    if s["worst_level"] == risk.NO_TRAVEL:
        return (f"Every route crosses a No Travel checkpoint. {best['name']} has the least exposure "
                f"({s['no_travel_miles']} mi No Travel), but delaying departure is advised.")
    if s["severe_miles"] == 0 and s["high_miles"] == 0:
        why = "it has no Severe or High risk miles"
    else:
        why = f"it has the fewest Severe miles ({s['severe_miles']}) and High miles ({s['high_miles']})"
    return f"{best['name']} is recommended: {why}, with an average risk of {s['avg_risk']} on a 0-4 scale."
