"""Per-route summary and ranking. Pure functions, no I/O."""
from .risk import HIGH, LEVEL_NAMES, NO_TRAVEL, SEVERE


def summarize(checkpoints):
    """checkpoints: dicts with `level` and `segment_miles`."""
    miles = [0.0] * 5
    for c in checkpoints:
        miles[c["level"]] += c["segment_miles"]
    total = sum(miles)
    if total > 0:
        avg = sum(level * m for level, m in enumerate(miles)) / total
    else:  # degenerate zero-length route
        avg = float(max((c["level"] for c in checkpoints), default=0))
    worst = max((c["level"] for c in checkpoints), default=0)
    return {
        "miles_by_level": {LEVEL_NAMES[i]: round(miles[i], 2) for i in range(5)},
        "severe_miles": round(miles[SEVERE], 2),
        "high_miles": round(miles[HIGH], 2),
        "no_travel_miles": round(miles[NO_TRAVEL], 2),
        "avg_risk": round(avg, 3),
        "worst_level": worst,
        "worst_label": LEVEL_NAMES[worst],
    }


def rank_key(route):
    """Lower is better. Routes crossing a No Travel checkpoint are only
    chosen if every route has one. Then: fewest Severe miles, fewest High
    miles, lowest average risk, shortest duration."""
    s = route["summary"]
    return (
        s["no_travel_miles"] > 0 or s["worst_level"] == NO_TRAVEL,
        s["severe_miles"],
        s["high_miles"],
        s["avg_risk"],
        route["duration_s"],
    )


def rank(routes):
    """Sets `rank` (1 = best) and `recommended` on each route; returns them best-first."""
    ordered = sorted(routes, key=rank_key)
    for i, r in enumerate(ordered):
        r["rank"] = i + 1
        r["recommended"] = i == 0
    return ordered
