"""
solver_checks.py — Issue 3 robustness checks (run offline against test_ten).

CHECK A — Determinism
  The TSP stage now stops on a solution COUNT, not wall-clock time. Solve each
  objective several times and confirm the stop order is byte-identical every run.

CHECK B — Matched solver effort for D and T
  The eco route gets TSP + 5 SA rounds; distance/duration get TSP only. That is
  only fair if the TSP already solves distance/duration to (near-)optimum. On the
  small test_ten instances we can brute-force the true optimum over the middle
  stops and measure the gap. A ~0 gap means no SA is needed for D/T — the asymmetry
  is justified, not a bias. (If the gap were large, D/T would need refinement too.)

Usage:  python checks/solver_checks.py
"""
import sys
from itertools import permutations
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDY = HERE.parent
sys.path.insert(0, str(STUDY))

import engine          # noqa: E402  (sets up backend path, imports RouteOptimizer)
import instances as inst_io  # noqa: E402

REPEATS = 5


def route_sum(order, matrix):
    return sum(matrix[order[i]][order[i + 1]] for i in range(len(order) - 1))


def brute_force_optimum(matrix):
    """Minimum open-path matrix sum over all orderings of the middle stops
    (first and last stay fixed). Only tractable for small n — fine for test_ten."""
    n = len(matrix)
    middle = list(range(1, n - 1))
    best_order, best_cost = None, float("inf")
    for perm in permutations(middle):
        order = [0, *perm, n - 1]
        c = route_sum(order, matrix)
        if c < best_cost:
            best_cost, best_order = c, order
    return best_order, best_cost


def main():
    opt = engine.make_optimizer()
    insts = inst_io.build_fixture_instances("check")

    print("=== CHECK A: determinism (same order every run) ===")
    all_det = True
    for inst in insts:
        m = inst["matrices"]
        labels = inst["labels"]
        d = {tuple(opt._solve_tsp(m["distance_km"], labels)) for _ in range(REPEATS)}
        t = {tuple(opt._solve_tsp(m["duration_min"], labels)) for _ in range(REPEATS)}
        e = {tuple(engine.solve_instance(inst, opt, seed=inst["seed"])["eco"]["order"])
             for _ in range(REPEATS)}
        ok = len(d) == 1 and len(t) == 1 and len(e) == 1
        all_det &= ok
        print(f"  {inst['instance_id']:<16} n={inst['factors']['n']:<2} "
              f"dist={'OK' if len(d)==1 else 'VARIES'} "
              f"dur={'OK' if len(t)==1 else 'VARIES'} "
              f"eco={'OK' if len(e)==1 else 'VARIES'}")
    print(f"  -> determinism: {'ALL IDENTICAL' if all_det else 'NON-DETERMINISTIC'}\n")

    print("=== CHECK B: D/T matched-effort (TSP vs brute-force optimum) ===")
    worst = 0.0
    for inst in insts:
        m, labels = inst["matrices"], inst["labels"]
        for name, matrix in (("D", m["distance_km"]), ("T", m["duration_min"])):
            tsp = opt._solve_tsp(matrix, labels)
            tsp_cost = route_sum(tsp, matrix)
            _, opt_cost = brute_force_optimum(matrix)
            gap = (tsp_cost - opt_cost) / opt_cost * 100 if opt_cost else 0.0
            worst = max(worst, gap)
            flag = "" if gap < 1e-6 else "  <-- gap"
            print(f"  {inst['instance_id']:<16} {name}: TSP={tsp_cost:9.4f} "
                  f"opt={opt_cost:9.4f} gap={gap:6.3f}%{flag}")
    print(f"  -> worst D/T optimality gap: {worst:.4f}%")
    verdict = ("D and T are solved to optimum by TSP alone — no SA needed; the "
               "eco-only SA asymmetry is justified." if worst < 1e-6 else
               "D/T show a gap — add a refinement pass for matched effort.")
    print(f"  -> {verdict}")


if __name__ == "__main__":
    main()
