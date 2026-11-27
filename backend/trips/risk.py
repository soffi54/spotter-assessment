"""Weather risk classification. Pure functions, no I/O.

Levels are integers so they can be compared and averaged:
0 Low, 1 Moderate, 2 High, 3 Severe, 4 No Travel.
"""

LOW, MODERATE, HIGH, SEVERE, NO_TRAVEL = range(5)
LEVEL_NAMES = ["Low", "Moderate", "High", "Severe", "No Travel"]

# Upper bounds (inclusive/exclusive noted per condition) for Low..Severe.
# Anything above the last bound is No Travel.
#   wind (mph):   <25 | 25-34 | 35-44 | 45-54 | >=55   -> upper bound exclusive
#   rain (in/hr): <0.10 | 0.10-0.25 | 0.25-0.50 | 0.50-1.00 | >1.00 -> Low is exclusive, rest inclusive
#   snow (in/hr): <0.5 | 0.5-1.0 | 1.0-2.0 | 2.0-3.0 | >3.0 -> Low is exclusive, rest inclusive
# A value exactly on a shared boundary (e.g. rain 0.25) goes to the lower
# band, except where the table writes "<" (Low) or ">=" (wind No Travel).


def classify_wind(mph: float) -> int:
    if mph < 25:
        return LOW
    if mph < 35:
        return MODERATE
    if mph < 45:
        return HIGH
    if mph < 55:
        return SEVERE
    return NO_TRAVEL


def _classify_inclusive(value: float, low_lt: float, bounds: tuple) -> int:
    if value < low_lt:
        return LOW
    for level, upper in zip((MODERATE, HIGH, SEVERE), bounds):
        if value <= upper:
            return level
    return NO_TRAVEL


def classify_rain(in_per_hr: float) -> int:
    return _classify_inclusive(in_per_hr, 0.10, (0.25, 0.50, 1.00))


def classify_snow(in_per_hr: float) -> int:
    return _classify_inclusive(in_per_hr, 0.5, (1.0, 2.0, 3.0))


def wind_load_override(mph: float, load_lbs: float) -> int:
    """Minimum level imposed by the load rules (LOW when none applies)."""
    if mph >= 55:
        return NO_TRAVEL
    if 45 <= mph < 55 and load_lbs > 30_000:
        return NO_TRAVEL
    if 35 <= mph < 45 and load_lbs > 40_000:
        return SEVERE
    return LOW


def assess(wind_mph: float, rain_in_hr: float, snow_in_hr: float, load_lbs: float) -> dict:
    """Classify one checkpoint. Overall risk is the worst of the three
    conditions and the load override."""
    wind = max(classify_wind(wind_mph), wind_load_override(wind_mph, load_lbs))
    rain = classify_rain(rain_in_hr)
    snow = classify_snow(snow_in_hr)
    level = max(wind, rain, snow)
    drivers = [n for n, v in (("wind", wind), ("rain", rain), ("snow", snow)) if v == level and level > LOW]
    return {
        "level": level,
        "label": LEVEL_NAMES[level],
        "wind_level": wind,
        "rain_level": rain,
        "snow_level": snow,
        "drivers": drivers,
    }
