import re
from datetime import datetime, timezone

import requests
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import routing, service

INTERVALS = (10, 25, 50)


def _bad(msg, status=400):
    return Response({"error": msg}, status=status)


def _place(value, name):
    """Accept {lat, lon, label} from the autocomplete, or free text to geocode."""
    if isinstance(value, dict) and "lat" in value and "lon" in value:
        try:
            lat, lon = float(value["lat"]), float(value["lon"])
        except (TypeError, ValueError):
            raise ValueError(f"{name} has invalid coordinates.")
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError(f"{name} coordinates are out of range.")
        return {"lat": lat, "lon": lon, "label": str(value.get("label") or f"{lat:.4f}, {lon:.4f}")}
    if isinstance(value, str) and value.strip():
        hits = routing.geocode(value.strip(), limit=1)
        if not hits:
            raise ValueError(f"Could not find \"{value}\".")
        return hits[0]
    raise ValueError(f"{name} is required.")


@api_view(["GET"])
def geocode(request):
    q = request.query_params.get("q", "").strip()
    if len(q) < 3:
        return Response([])
    try:
        return Response(routing.geocode(q))
    except requests.RequestException:
        return _bad("Place search is unavailable right now.", 502)


@api_view(["POST"])
def plan_trip(request):
    d = request.data
    try:
        origin = _place(d.get("origin"), "Origin")
        dest = _place(d.get("destination"), "Destination")
        load = float(d.get("load_lbs"))
        if not 0 <= load <= 200_000:
            raise ValueError("Load weight must be between 0 and 200,000 lb.")
        interval = int(d.get("interval_miles", 25))
        if interval not in INTERVALS:
            raise ValueError("Sampling interval must be 10, 25 or 50 miles.")
        raw = re.sub(r"(\.\d{6})\d+", r"\1", str(d.get("departure")).replace("Z", "+00:00"))
        departure = datetime.fromisoformat(raw)
        if departure.tzinfo is None:
            departure = departure.replace(tzinfo=timezone.utc)
    except (TypeError, ValueError) as e:
        msg = str(e)
        if "load_lbs" in msg or "float" in msg:
            msg = "Load weight must be a number."
        elif "isoformat" in msg or "Invalid isoformat" in msg:
            msg = "Departure must be a valid date and time."
        return _bad(msg)
    except requests.RequestException:
        return _bad("Place search is unavailable right now.", 502)

    try:
        return Response(service.plan(origin, dest, departure, load, interval))
    except routing.RoutingError as e:
        return _bad(str(e), 502)
    except requests.RequestException:
        return _bad("A weather or routing service did not respond. Please try again.", 502)
