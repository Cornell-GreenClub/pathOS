"""
run_study.py — solve every instance three ways and write the tidy results table.

Pipeline per instance:
  1. Solve E (eco), D (distance), T (duration) from the cached matrices (engine.py).
  2. For each pair (E-D, E-T, D-T) compute ordering + geometry + outcome metrics.
  3. Emit one row per (instance x pair) with factors, metrics and QC flags,
     following the frozen schema in schema.py.

It also writes a companion noise-floor table (eco solved twice with two seeds on a
subsample) that H1 is tested against, and prints a quality-control summary.

Usage:
  python run_study.py --source fixtures                 # offline pilot (test_ten)
  python run_study.py --source instances/               # a generated instance set
"""
import argparse
import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import schema                                  # noqa: E402
import instances as inst_io                    # noqa: E402
import engine                                  # noqa: E402
from metrics import ordering, geometry, outcomes  # noqa: E402

# Which two objectives each pair compares (A = greener/first, B = baseline).
PAIRS = [("E-D", "eco", "distance"),
         ("E-T", "eco", "duration"),
         ("D-T", "distance", "duration")]


def _coord(inst, idx, axis):
    coords = inst.get("coords")
    if not coords:
        return ""
    return coords[idx].get("lat" if axis == "lat" else "lng", "")


def build_rows(inst, solved):
    """Return the 3 result rows (one per pair) for one solved instance."""
    f = inst["factors"]
    base = {
        "instance_id": inst["instance_id"], "config_id": inst["config_id"],
        "seed": inst["seed"], "source": inst["source"],
        "n": f["n"], "region": f["region"], "vehicle": f["vehicle"],
        "sampling": f["sampling"], "n_clusters": f["n_clusters"],
        "depot_lat": _coord(inst, inst["depot_index"], "lat"),
        "depot_lon": _coord(inst, inst["depot_index"], "lng"),
        "final_lat": _coord(inst, inst["final_index"], "lat"),
        "final_lon": _coord(inst, inst["final_index"], "lng"),
        "stops_hash": inst_io.stops_hash(inst.get("coords") or inst["labels"]),
    }
    rows = []
    for pair, obj_a, obj_b in PAIRS:
        a, b = solved[obj_a], solved[obj_b]
        nodes_a = a.get("node_ids")  # present only on a live OSRM run
        nodes_b = b.get("node_ids")
        seg_j, shared_km, union_km = geometry.segment_jaccard(nodes_a, nodes_b)

        row = dict(base)
        row.update({
            "pair": pair, "obj_a": obj_a, "obj_b": obj_b,
            "order_a": a["order"], "order_b": b["order"],
            "distance_km_a": a["distance_km"], "distance_km_b": b["distance_km"],
            "duration_min_a": a["duration_min"], "duration_min_b": b["duration_min"],
            "fuel_l_a": a["fuel_l"], "fuel_l_b": b["fuel_l"],
            "co2_kg_a": a["co2_kg"], "co2_kg_b": b["co2_kg"],
            "segment_jaccard": seg_j, "shared_road_km": shared_km, "union_road_km": union_km,
            "geometry_ok": nodes_a is not None and nodes_b is not None,
            "status": "ok", "excluded": False, "exclusion_reason": "",
        })
        row.update(ordering.all_ordering_metrics(a["order"], b["order"]))
        row.update(outcomes.outcomes(a, b))
        rows.append(row)
    return rows


def excluded_rows(inst, reason):
    """Emit placeholder rows (status + reason) for an instance that failed to solve."""
    f = inst["factors"]
    rows = []
    for pair, obj_a, obj_b in PAIRS:
        rows.append({
            "instance_id": inst["instance_id"], "config_id": inst["config_id"],
            "seed": inst["seed"], "source": inst["source"], "n": f["n"],
            "region": f["region"], "vehicle": f["vehicle"], "sampling": f["sampling"],
            "n_clusters": f["n_clusters"], "pair": pair, "obj_a": obj_a, "obj_b": obj_b,
            "status": reason, "excluded": True, "exclusion_reason": reason,
            "geometry_ok": False,
        })
    return rows


def run_noise_floor(insts, optimizer, cfg):
    """Solve eco twice (two seeds) on a subsample; self-distance = the H1 baseline."""
    nf = cfg["noise_floor"]
    rng = random.Random(cfg["solver"]["seed_base"])
    k = max(1, round(len(insts) * nf["subsample_fraction"]))
    subsample = rng.sample(insts, k)
    rows = []
    for inst in subsample:
        try:
            a = engine.solve_instance(inst, optimizer, seed=nf["seed_a"])["eco"]["order"]
            b = engine.solve_instance(inst, optimizer, seed=nf["seed_b"])["eco"]["order"]
        except Exception:
            continue
        rows.append({
            "instance_id": inst["instance_id"], "config_id": inst["config_id"],
            "n": inst["factors"]["n"], "seed_a": nf["seed_a"], "seed_b": nf["seed_b"],
            "kendall_tau_self": ordering.kendall_tau_normalized(a, b),
            "adjacency_jaccard_self": ordering.adjacency_jaccard(a, b),
            "segment_jaccard_self": "",  # needs OSRM node data
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="fixtures",
                    help="'fixtures' for the offline test_ten pilot, or a path to an instances/ dir")
    ap.add_argument("--config", default=str(HERE / "config" / "study_config.json"))
    ap.add_argument("--out", default=str(HERE / "results"))
    ap.add_argument("--no-noise-floor", action="store_true")
    args = ap.parse_args()

    cfg = json.loads(Path(args.config).read_text())
    optimizer = engine.make_optimizer(
        solution_limit=cfg["solver"]["solution_limit"],
        time_limit_seconds=cfg["solver"]["time_limit_seconds"],
    )

    if args.source == "fixtures":
        insts = inst_io.build_fixture_instances(cfg["config_id"],
                                                cfg["vehicle"]["weight_kg"],
                                                cfg["vehicle"]["fuel_type"])
        tag = "pilot"
    else:
        insts = inst_io.load_instances(args.source)
        tag = "results"

    all_rows, ok, failed = [], 0, 0
    for inst in insts:
        try:
            solved = engine.solve_instance(inst, optimizer, seed=inst["seed"])
            all_rows.extend(build_rows(inst, solved))
            ok += 1
        except Exception as e:
            all_rows.extend(excluded_rows(inst, "failed_solve"))
            failed += 1
            print(f"  ! {inst['instance_id']}: failed_solve ({e})")

    out_dir = Path(args.out)
    results_path = schema.write_csv(out_dir / f"{tag}.csv", all_rows)

    nf_note = "skipped"
    if not args.no_noise_floor:
        nf_rows = run_noise_floor(insts, optimizer, cfg)
        schema.write_csv(out_dir / f"{tag}_noise_floor.csv", nf_rows, schema.NOISE_FLOOR_COLUMNS)
        nf_note = f"{len(nf_rows)} instances -> {tag}_noise_floor.csv"

    print("\n=== run_study summary ===")
    print(f"instances attempted : {len(insts)}")
    print(f"  ok                 : {ok}")
    print(f"  failed_solve       : {failed}")
    print(f"rows written         : {len(all_rows)}  ({len(PAIRS)} pairs x instances)")
    print(f"results table        : {results_path}")
    print(f"noise floor          : {nf_note}")


if __name__ == "__main__":
    main()
