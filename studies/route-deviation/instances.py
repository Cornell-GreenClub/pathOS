"""
instances.py — instance representation, load/save, and the fixtures adapter.

An "instance" is one set of stops with everything needed to solve and score it,
including the CACHED matrices (so run day never touches OSRM). It is stored as a
single JSON file. Shape:

    {
      "instance_id", "config_id", "seed", "source",
      "factors": {"n","region","vehicle","sampling","n_clusters"},
      "vehicle_weight_kg", "fuel_type", "fuel_correction", "co2_kg_per_liter",
      "betas": {Intercept, Total_Distance_km, Dist_x_Weight, Elev_x_Weight, Dist_x_Speed2},
      "labels": [...], "coords": [{"lat","lng"}, ...] | null,
      "depot_index", "final_index",
      "weights_by_index": {"0": kg, ...},
      "matrices": {"distance_km","duration_min","elevation_m","speed_kmh","fuel"},
      "geometry_cached": bool
    }

This module also adapts the existing offline fixtures in
backend/testing/test_ten/ into that shape, which is how the pilot runs with no
OSRM server.
"""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
_BETA_BOUNDARIES = ROOT / "backend" / "app" / "beta_boundaries.json"
TEST_TEN = ROOT / "backend" / "testing" / "test_ten"


# ----------------------------------------------------------------------------- #
#  betas (mirrors MatrixBuilder._select_betas so the study uses production betas)
# ----------------------------------------------------------------------------- #
def load_betas_for_weight(vehicle_weight_kg):
    """Return (betas_dict, fuel_corrections, co2_factors) for a vehicle weight."""
    bb = json.loads(_BETA_BOUNDARIES.read_text(encoding="utf-8"))
    w = int(vehicle_weight_kg)
    bucket = "0_5k" if w < 5000 else "5k_10k" if w < 10000 else "10k_20k" if w < 20000 else "20k"
    c = bb[bucket]
    betas = {
        "Intercept": c["Intercept"],
        "Total_Distance_km": c["Total_Distance_km"],
        "Dist_x_Weight": c["Dist_x_Weight"],
        "Elev_x_Weight": c["Elev_x_Weight"],
        "Dist_x_Speed2": c["Dist_x_Speed2"],
    }
    return betas, bb["fuel_corrections"], bb["co2_kg_per_liter"]


def fuel_matrix_from(distance_km, elevation_m, speed_kmh, betas, vehicle_weight_kg,
                     fuel_correction):
    """Rebuild the base-weight fuel matrix from the geometry matrices + betas.

    Same formula as MatrixBuilder.build(); used so a cached instance's fuel matrix
    always matches the betas we actually solve/score with.
    """
    n = len(distance_km)
    w = vehicle_weight_kg
    fuel = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            d, e, s = distance_km[i][j], elevation_m[i][j], speed_kmh[i][j]
            raw = (betas["Intercept"]
                   + betas["Total_Distance_km"] * d
                   + betas["Dist_x_Weight"] * (d * w)
                   + betas["Elev_x_Weight"] * (e * w)
                   + betas["Dist_x_Speed2"] * (d * s * s))
            fuel[i][j] = max(0.0, raw * fuel_correction)
    return fuel


def stops_hash(coords_or_labels):
    """Short stable hash identifying a stop set (for provenance in the results table)."""
    blob = json.dumps(coords_or_labels, sort_keys=True).encode("utf-8")
    return hashlib.sha1(blob).hexdigest()[:12]


# ----------------------------------------------------------------------------- #
#  load / save
# ----------------------------------------------------------------------------- #
def save_instance(inst, out_dir):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{inst['instance_id']}.json"
    path.write_text(json.dumps(inst, indent=2), encoding="utf-8")
    return path


def load_instance(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_instances(in_dir):
    return [load_instance(p) for p in sorted(Path(in_dir).glob("*.json"))]


# ----------------------------------------------------------------------------- #
#  fixtures adapter (offline pilot source)
# ----------------------------------------------------------------------------- #
def _read_matrix_csv(path):
    rows = list(csv.reader(open(path, newline="", encoding="utf-8")))
    return [[float(v) for v in r[1:]] for r in rows[1:]]


def fixture_to_instance(folder, config_id, vehicle_weight_kg=9000, fuel_type="diesel"):
    """Convert one backend/testing/test_ten/test_route_* folder into an instance.

    The cached distance/duration/elevation/speed matrices are reused as-is; the
    fuel matrix is REBUILT with today's production betas so the pilot reflects the
    current cost model (the fixtures were generated with older betas)."""
    folder = Path(folder)
    meta = json.loads((folder / "metadata.json").read_text())
    weights = json.loads((folder / "stop_weights.json").read_text())

    dm = _read_matrix_csv(folder / "distance_matrix.csv")
    dur = _read_matrix_csv(folder / "duration_matrix.csv")
    em = _read_matrix_csv(folder / "elevation_matrix.csv")
    sm = _read_matrix_csv(folder / "speed_matrix.csv")

    betas, fuel_corr_map, co2_map = load_betas_for_weight(vehicle_weight_kg)
    fuel_correction = fuel_corr_map.get(fuel_type, 1.0) if vehicle_weight_kg < 5000 else 1.0
    fuel = fuel_matrix_from(dm, em, sm, betas, vehicle_weight_kg, fuel_correction)

    labels = meta["labels"]
    n = len(labels)
    return {
        "instance_id": f"fix_{folder.name}",
        "config_id": config_id,
        "seed": int(folder.name.split("_")[-1]),  # stable per fixture
        "source": f"fixture:{folder.name}",
        "factors": {
            "n": n, "region": "ithaca_fixture", "vehicle": f"diesel_{int(vehicle_weight_kg)}kg",
            "sampling": "fixture", "n_clusters": None,
        },
        "vehicle_weight_kg": float(vehicle_weight_kg),
        "fuel_type": fuel_type,
        "fuel_correction": fuel_correction,
        "co2_kg_per_liter": co2_map.get(fuel_type, 2.68),
        "betas": betas,
        "labels": labels,
        "coords": None,                 # fixtures carry no coordinates
        "depot_index": 0,
        "final_index": n - 1,
        "weights_by_index": {str(i): weights["by_index"].get(str(i), 0.0) for i in range(n)},
        "matrices": {
            "distance_km": dm, "duration_min": dur,
            "elevation_m": em, "speed_kmh": sm, "fuel": fuel,
        },
        "geometry_cached": False,       # no OSM node sequences in fixtures
    }


def build_fixture_instances(config_id, vehicle_weight_kg=9000, fuel_type="diesel"):
    """All test_ten fixtures as instances (the offline pilot set)."""
    out = []
    for folder in sorted(TEST_TEN.glob("test_route_*")):
        if folder.is_dir():
            out.append(fixture_to_instance(folder, config_id, vehicle_weight_kg, fuel_type))
    return out
