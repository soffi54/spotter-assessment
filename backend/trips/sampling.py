"""Checkpoint sampling along a route polyline. Pure functions, no I/O."""
import math

M_PER_MILE = 1609.344
EARTH_R = 6_371_000.0


def haversine_m(a, b) -> float:
    """a, b are (lon, lat)."""
    lon1, lat1, lon2, lat2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_R * math.asin(math.sqrt(h))


def cumulative(coords, total_duration_s, seg_durations=None):
    """Return (dist_m[], dur_s[]) cumulative at every polyline vertex.

    Durations come from per-segment routing annotations when they line up with
    the geometry; otherwise total duration is spread proportionally to distance.
    """
    dist = [0.0]
    for i in range(1, len(coords)):
        dist.append(dist[-1] + haversine_m(coords[i - 1], coords[i]))
    if seg_durations and len(seg_durations) == len(coords) - 1:
        dur = [0.0]
        for s in seg_durations:
            dur.append(dur[-1] + s)
    else:
        total = dist[-1] or 1.0
        dur = [total_duration_s * d / total for d in dist]
    return dist, dur


def _interp(coords, dist, dur, target_m):
    # binary search for the segment containing target_m
    lo, hi = 0, len(dist) - 1
    while lo < hi - 1:
        mid = (lo + hi) // 2
        if dist[mid] <= target_m:
            lo = mid
        else:
            hi = mid
    span = dist[hi] - dist[lo]
    t = 0.0 if span == 0 else (target_m - dist[lo]) / span
    lon = coords[lo][0] + t * (coords[hi][0] - coords[lo][0])
    lat = coords[lo][1] + t * (coords[hi][1] - coords[lo][1])
    return lon, lat, dur[lo] + t * (dur[hi] - dur[lo])


def sample_checkpoints(coords, dist, dur, interval_miles):
    """Checkpoints at 0, N, 2N ... miles plus the destination.

    Each checkpoint owns the stretch up to the next one (`segment_miles`);
    the destination owns 0 miles, so it never skews the mileage totals.
    """
    total_m = dist[-1]
    step = interval_miles * M_PER_MILE
    marks = []
    d = 0.0
    while d < total_m - 1e-6:
        marks.append(d)
        d += step
    marks.append(total_m)
    out = []
    for i, m in enumerate(marks):
        lon, lat, t = _interp(coords, dist, dur, m)
        nxt = marks[i + 1] if i + 1 < len(marks) else m
        out.append({
            "index": i,
            "lat": lat,
            "lon": lon,
            "mile": m / M_PER_MILE,
            "eta_offset_s": t,
            "segment_miles": (nxt - m) / M_PER_MILE,
        })
    return out
