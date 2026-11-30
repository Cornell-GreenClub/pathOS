"""
generate_instances.py — create the study's instance set and CACHE their matrices.

Two modes:

  --from-fixtures       Materialize the offline test_ten fixtures as instance
                        JSONs (no network). Used for the pilot / smoke runs.

  (default, real)       For each stop count, sample stop sets inside the frozen
                        Ithaca box, call OSRM once per instance for the distance/
                        duration table, build all matrices with MatrixBuilder
                        (elevation via ORS or 0 m), and write each instance — WITH
                        its matrices cached — to instances/. After this runs once,
                        the whole study is reproducible offline: run day never
                        needs OSRM again.

Usage:
  python generate_instances.py --from-fixtures
  python generate_instances.py                       # needs OSRM_HOST reachable
  OSRM_HOST=http://1.2.3.4:5000 python generate_instances.py
"""
import argparse
import json
import os
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "backend" / "app"))  # for MatrixBuilder in real mode
import instances as inst_io  # noqa: E402


def load_config(path):
    return json.loads(Path(path).read_text())


# ----------------------------------------------------------------------------- #
#  Stop sampling (real mode)
# ----------------------------------------------------------------------------- #
def sample_coords(rng, box, n, sampling, cfg):
    """Return n {'lat','lng'} dicts, uniform or clustered within the region box."""
    def uni():
        return {"lat": rng.uniform(box["min_lat"], box["max_lat"]),
                "lng": rng.uniform(box["min_lng"], box["max_lng"])}

    if sampling == "uniform":
        return [uni() for _ in range(n)]

    n_clusters = rng.choice(cfg["sampling"]["clustered_clusters"])
    radius = cfg["sampling"]["cluster_radius_deg"]
    centers = [uni() for _ in range(n_clusters)]
    coords = []
    for _ in range(n):
        c = rng.choice(centers)
        coords.append({"lat": c["lat"] + rng.uniform(-radius, radius),
                       "lng": c["lng"] + rng.uniform(-radius, radius)})
    return coords


def osrm_table(host, coords, timeout=30):
    """Call the OSRM Table API; return (distances_m, durations_s)."""
    import requests
    pts = ";".join(f"{c['lng']},{c['lat']}" for c in coords)
    url = f"{host}/table/v1/driving/{pts}?annotations=distance,duration"
    r = requests.get(url, timeout=timeout)
    r.raise_for_status()
    data = r.json()
    if data.get("code") != "Ok":
        raise RuntimeError(f"OSRM table error: {data.get('code')} {data.get('message','')}")
    return data["distances"], data["durations"]


def generate_real(cfg, out_dir):
    """Sample + OSRM-fetch + cache every instance. Requires OSRM reachable."""
    from matrix_builder import MatrixBuilder  # type: ignore  # on sys.path at runtime (backend/app)

    host = os.environ.get("OSRM_HOST", cfg["osrm_host"])
    mb = MatrixBuilder()
    box = cfg["region_boxes"][cfg["primary_region"]]
    vehicle = cfg["vehicle"]
    wmin, wmax = cfg["sampling"]["pickup_weight_kg_range"]
    betas = mb.get_physics_betas(vehicle["weight_kg"])
    co2 = cfg["co2_kg_per_liter"].get(vehicle["fuel_type"], 2.68)

    made = 0
    for n in cfg["stop_counts"]:
        for i in range(cfg["instances_per_count"]):
            seed = cfg["solver"]["seed_base"] + n * 1000 + i
            rng = random.Random(seed)
            sampling = "uniform" if i < cfg["instances_per_count"] * cfg["sampling"]["uniform_fraction"] else "clustered"
            coords = sample_coords(rng, box, n, sampling, cfg)
            try:
                dist_m, dur_s = osrm_table(host, coords)
            except Exception as e:
                print(f"  ! n={n} i={i}: OSRM fetch failed ({e}); skipping")
                continue
            m = mb.build(dist_m, dur_s, coords, vehicle["weight_kg"], vehicle["fuel_type"])
            weights = {str(j): (0.0 if j in (0, n - 1) else round(rng.uniform(wmin, wmax), 1))
                       for j in range(n)}
            inst = {
                "instance_id": f"n{n:02d}_i{i:02d}_s{seed}",
                "config_id": cfg["config_id"], "seed": seed,
                "source": f"generated:{cfg['primary_region']}",
                "factors": {"n": n, "region": cfg["primary_region"],
                            "vehicle": vehicle["name"], "sampling": sampling,
                            "n_clusters": None},
                "vehicle_weight_kg": float(vehicle["weight_kg"]),
                "fuel_type": vehicle["fuel_type"],
                "fuel_correction": m["fuel_correction"],
                "co2_kg_per_liter": co2,
                "betas": betas,
                "labels": [f"Stop_{j}" for j in range(n)],
                "coords": coords,
                "depot_index": 0, "final_index": n - 1,
                "weights_by_index": weights,
                "matrices": {
                    "distance_km": m["distance_matrix"], "duration_min": m["duration_matrix"],
                    "elevation_m": m["elevation_matrix"], "speed_kmh": m["speed_matrix"],
                    "fuel": m["fuel_matrix"],
                },
                "geometry_cached": False,
            }
            inst_io.save_instance(inst, out_dir)
            made += 1
    return made


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-fixtures", action="store_true",
                    help="materialize test_ten fixtures instead of sampling + OSRM")
    ap.add_argument("--config", default=str(HERE / "config" / "study_config.json"))
    ap.add_argument("--out", default=str(HERE / "instances"))
    args = ap.parse_args()

    cfg = load_config(args.config)
    out_dir = Path(args.out)

    if args.from_fixtures:
        insts = inst_io.build_fixture_instances(cfg["config_id"],
                                                cfg["vehicle"]["weight_kg"],
                                                cfg["vehicle"]["fuel_type"])
        for inst in insts:
            inst_io.save_instance(inst, out_dir)
        print(f"Wrote {len(insts)} fixture instances -> {out_dir}")
    else:
        made = generate_real(cfg, out_dir)
        print(f"Wrote {made} generated instances -> {out_dir}")


if __name__ == "__main__":
    main()
