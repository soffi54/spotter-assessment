"""Geocoding (Nominatim) and routing (OSRM). Both are free and need no key.

OSRM's public demo server only has a car profile, so routes are car-network
routes, not truck-restricted ones. Swap `route()` for OpenRouteService's
driving-hgv profile if truck restrictions matter.
"""
import requests
from django.conf import settings

NOMINATIM = "https://nominatim.openstreetmap.org/search"
OSRM = "https://router.project-osrm.org/route/v1/driving"
WANTED_ROUTES = 3


class RoutingError(Exception):
    pass


def _headers():
    # Nominatim's usage policy requires an identifying User-Agent.
    contact = getattr(settings, "CONTACT_EMAIL", "")
    return {"User-Agent": "SpotterTruckRouting/1.0" + (f" ({contact})" if contact else "")}


def geocode(query: str, limit: int = 5):
    r = requests.get(NOMINATIM, params={"q": query, "format": "jsonv2", "limit": limit}, headers=_headers(), timeout=15)
    r.raise_for_status()
    return [{"label": x["display_name"], "lat": float(x["lat"]), "lon": float(x["lon"])} for x in r.json()]


def _osrm(waypoints, alternatives):
    coords = ";".join(f"{lon:.6f},{lat:.6f}" for lon, lat in waypoints)
    params = {
        "overview": "full",
        "geometries": "geojson",
        "annotations": "duration",
        "alternatives": "3" if alternatives else "false",
    }
    r = requests.get(f"{OSRM}/{coords}", params=params, headers=_headers(), timeout=40)
    if r.status_code == 429:
        raise RoutingError("The routing service is rate limiting us. Try again in a few seconds.")
    if r.status_code != 200:
        raise RoutingError(f"Routing failed ({r.status_code}). Check that both places are reachable by road.")
    data = r.json()
    if data.get("code") != "Ok":
        raise RoutingError(data.get("message") or "No route found between those places.")
    out = []
    for rt in data["routes"]:
        ann = [s for leg in rt["legs"] for s in leg.get("annotation", {}).get("duration", [])]
        out.append({
            "coords": rt["geometry"]["coordinates"],
            "distance_m": rt["distance"],
            "duration_s": rt["duration"],
            "seg_durations": ann,
        })
    return out


def _is_duplicate(a, b):
    return abs(a["distance_m"] - b["distance_m"]) / a["distance_m"] < 0.01 and \
        abs(a["duration_s"] - b["duration_s"]) / a["duration_s"] < 0.01


def _detour_waypoint(origin, dest, side):
    """Midpoint pushed sideways by 20% of the trip length, to force a different road."""
    (x1, y1), (x2, y2) = origin, dest
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    dx, dy = x2 - x1, y2 - y1
    return mx - side * 0.2 * dy, my + side * 0.2 * dx


def routes(origin, dest):
    """origin, dest: (lon, lat). Returns up to 3 distinct routes."""
    found = _osrm([origin, dest], alternatives=True)
    if len(found) < WANTED_ROUTES:
        for side in (1, -1):
            if len(found) >= WANTED_ROUTES:
                break
            try:
                cand = _osrm([origin, _detour_waypoint(origin, dest, side), dest], alternatives=False)[0]
            except RoutingError:
                continue
            # Reject detours that are absurdly long or duplicates of what we have.
            if cand["duration_s"] > found[0]["duration_s"] * 1.6:
                continue
            if not any(_is_duplicate(cand, f) for f in found):
                found.append(cand)
    found = found[:WANTED_ROUTES]
    for i, r in enumerate(found):
        r["name"] = f"Route {chr(65 + i)}"
    return found
