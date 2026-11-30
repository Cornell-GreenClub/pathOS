"""
Outcome metrics (RQ3) — what the greener route SAVES and what it COSTS.

Sign convention (frozen): delta = A - B, where A is the greener/first objective
(eco in E-D and E-T) and B is the baseline. So:
  * d_co2 < 0  -> A emits less carbon (the saving).
  * d_distance > 0 / d_duration > 0 -> A drives more / takes longer (the price).

`detour_type` classifies each instance:
  * tradeoff -> A saves carbon AND costs extra distance or time.
  * free_win -> A saves carbon with NO extra distance or time.
  * no_gain  -> A does not save carbon.
"""


def _pct(a, b):
    return (a - b) / b * 100.0 if b else None


def outcomes(a, b, eps=1e-9):
    """`a` and `b` are per-route metric dicts with keys
    distance_km, duration_min, fuel_l, co2_kg. Returns a dict of RQ3 metrics
    (keys match schema.COLUMNS)."""
    d_co2 = a["co2_kg"] - b["co2_kg"]
    d_dist = a["distance_km"] - b["distance_km"]
    d_dur = a["duration_min"] - b["duration_min"]
    co2_saved_kg = -d_co2  # positive = A saves carbon

    out = {
        "d_co2_kg": d_co2,
        "d_co2_pct": _pct(a["co2_kg"], b["co2_kg"]),
        "d_distance_km": d_dist,
        "d_distance_pct": _pct(a["distance_km"], b["distance_km"]),
        "d_duration_min": d_dur,
        "d_duration_pct": _pct(a["duration_min"], b["duration_min"]),
        "co2_sign": (1 if d_co2 > eps else (-1 if d_co2 < -eps else 0)),
        # grams of CO2 saved for each extra km / minute of driving (only defined
        # when A actually drives farther / longer).
        "g_co2_saved_per_extra_km": (co2_saved_kg * 1000.0 / d_dist) if d_dist > eps else None,
        "g_co2_saved_per_extra_min": (co2_saved_kg * 1000.0 / d_dur) if d_dur > eps else None,
    }

    if co2_saved_kg > eps and (d_dist > eps or d_dur > eps):
        out["detour_type"] = "tradeoff"
    elif co2_saved_kg > eps:
        out["detour_type"] = "free_win"
    else:
        out["detour_type"] = "no_gain"
    return out
