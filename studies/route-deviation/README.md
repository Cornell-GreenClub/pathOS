# Route-Deviation Study — pipeline

Measures how different the **greenest** route (E) is from the **shortest** (D) and
**fastest** (T) routes, and whether the extra driving is worth the carbon saved.
`PLAN.md` is the frozen pre-registration; this file is how to run the code.

## Quick start (offline pilot — no OSRM, no server)
```bash
cd studies/route-deviation
python run_study.py --source fixtures      # solves the 10 test_ten fixtures
python checks/solver_checks.py             # Issue 3: determinism + matched-effort
```
Outputs land in `results/` (git-ignored): `pilot.csv` and `pilot_noise_floor.csv`.

## Full run (real Ithaca instances — needs OSRM)
```bash
# 1. Generate + CACHE matrices once, while OSRM is reachable:
OSRM_HOST=http://<osrm-host>:5000 python generate_instances.py   # -> instances/
# 2. Solve + score (fully offline from here on, even if OSRM is down):
python run_study.py --source instances/                          # -> results/results.csv
```

## How it fits together
| File | What it does, in one line |
|------|---------------------------|
| `config/study_config.json` | Every frozen knob: region box, vehicle, stop counts, seeds, solver settings. |
| `generate_instances.py` | Makes the stop sets and **caches their matrices** (real: sample + OSRM; `--from-fixtures`: reuse `test_ten`). |
| `instances.py` | The instance file format (load/save) + the fixture→instance adapter. |
| `engine.py` | The measurement engine: solves E/D/T from cached matrices with the **real** `RouteOptimizer`. |
| `metrics/ordering.py` | RQ1 — how differently the stops are sequenced (Kendall τ, adjacency, displacement). |
| `metrics/geometry.py` | RQ2 — how much actual road two routes share (segment Jaccard). Descriptive only. |
| `metrics/outcomes.py` | RQ3 — CO₂ saved vs distance/time cost, and the detour's carbon efficiency. |
| `schema.py` | **The frozen results-table columns** — the single source of truth `analysis.py`/`figures.py` import. |
| `run_study.py` | Orchestrates: solve every instance → compute metrics → write the tidy CSV + noise floor + QC. |
| `checks/solver_checks.py` | Issue 3 robustness checks (run offline). |

## Design notes
- **Solve is offline from cached matrices**, not over HTTP `/optimize_route`. The
  engine calls the exact same `RouteOptimizer` and uses the endpoint's scoring
  formulas, so results match what the endpoint would return — but with no Flask
  server and no live OSRM, which makes run day reproducible. (This is a deliberate
  change from PLAN §7 step 4; the hypothesis-relevant metrics never need OSRM.)
- **Geometry (segment Jaccard)** needs OSM node sequences, which only a live OSRM
  run provides. Offline/pilot rows carry `geometry_ok = false` and leave it blank;
  this metric is descriptive-only, so the hypotheses (H1, H3) are unaffected.
- **Determinism:** the solver now stops on a fixed solution count, so the same
  instance yields the same routes every run (see `PLAN.md` §11).
