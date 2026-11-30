"""
schema.py — THE FROZEN RESULTS-TABLE SCHEMA (single source of truth).

Every row of the study's results table describes ONE route-pair within ONE
instance (e.g. "eco vs distance for instance fix_route_1"). The grain is
(instance x pair), pairs = E-D, E-T, D-T. ~instances x 3 rows.

`analysis.py` (Issue 1) and `figures.py` (Issue 2) MUST import COLUMNS from here
rather than hard-coding column names, so the three issues can never drift apart.

Frozen conventions
------------------
* Side A = the greener / first objective in the pair (eco for E-D and E-T).
  Side B = the baseline (distance or duration).
* Deltas are A - B. A NEGATIVE co2 delta means A emits less (good). A POSITIVE
  distance/duration delta means A drives more — the price paid for the saving.
* Units: distance km, duration min, fuel L, CO2 kg; detour efficiency g CO2 / extra unit.
"""

# Ordered column list. Keep this list = the exact CSV header, in this order.
COLUMNS = [
    # ---- identity & design factors (same for all 3 pairs of an instance) ----
    "instance_id",
    "config_id",
    "seed",
    "source",
    "n",                # stop count
    "region",
    "vehicle",
    "sampling",         # uniform | clustered | fixture
    "n_clusters",
    "depot_lat", "depot_lon",
    "final_lat", "final_lon",
    "stops_hash",

    # ---- which pair this row is ----
    "pair",             # E-D | E-T | D-T
    "obj_a", "obj_b",   # eco/distance/duration names behind side A / side B

    # ---- per-route absolutes ----
    "order_a", "order_b",            # stop-index sequences (JSON strings)
    "distance_km_a", "distance_km_b",
    "duration_min_a", "duration_min_b",
    "fuel_l_a", "fuel_l_b",
    "co2_kg_a", "co2_kg_b",

    # ---- ordering metrics (RQ1) ----
    "exact_match",
    "kendall_tau_norm",             # PRIMARY metric for H1
    "adjacency_jaccard",
    "mean_pos_disp",

    # ---- geometry metric (RQ2, descriptive) ----
    "segment_jaccard",
    "shared_road_km",
    "union_road_km",

    # ---- outcome metrics (RQ3) ----
    "d_co2_kg", "d_co2_pct",        # d_co2_kg is PRIMARY for H3
    "d_distance_km", "d_distance_pct",
    "d_duration_min", "d_duration_pct",
    "g_co2_saved_per_extra_km",
    "g_co2_saved_per_extra_min",
    "co2_sign",
    "detour_type",                  # tradeoff | free_win | no_gain

    # ---- quality / exclusions ----
    "status",                       # ok | failed_solve | unreachable_stop | geometry_fetch_failed
    "excluded",
    "exclusion_reason",
    "geometry_ok",
]

# Columns of the companion noise-floor table (eco solved twice with two seeds).
NOISE_FLOOR_COLUMNS = [
    "instance_id", "config_id", "n",
    "seed_a", "seed_b",
    "kendall_tau_self",
    "adjacency_jaccard_self",
    "segment_jaccard_self",
]


def write_csv(path, rows, columns=COLUMNS):
    """Write a list of dict rows to CSV using `columns` as the header/order.

    Missing keys become empty cells; list values are JSON-encoded so a cell like
    an order sequence round-trips cleanly.
    """
    import csv, json, os
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(columns)
        for r in rows:
            out = []
            for c in columns:
                v = r.get(c, "")
                if isinstance(v, (list, tuple)):
                    v = json.dumps(list(v))
                elif isinstance(v, bool):
                    v = str(v).lower()
                out.append(v)
            w.writerow(out)
    return path
