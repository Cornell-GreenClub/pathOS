# pathOS Route Deviation Study — Pre-Registration & Plan

**Frozen:** 2026-11-28 · **Poster due:** Wed 2026-12-02, 11:59 pm · **Owners:** Caleb + partner

> This file is the pre-registration. Hypotheses, metrics, design and exclusion
> rules below are frozen before the main batch runs. Anything decided or analyzed
> after the batch is labeled **post hoc**.

---

## 1. Overview (plain language — for any teammate)

pathOS plans delivery routes. Given a list of stops, it can order them three ways:

- **Greenest (E)** — the order that burns the least fuel / emits the least CO₂. This is pathOS's signature feature.
- **Shortest (D)** — the order with the least total distance.
- **Fastest (T)** — the order with the least total driving time.

This study asks one question with a measurable answer: **how different is the
greenest route from the shortest and fastest ones, and is the extra driving worth
the carbon it saves?**

We take many realistic sets of stops around Ithaca, solve each one all three ways,
and measure:

1. **Order** — how differently the stops are sequenced.
2. **Roads** — how much of the actual driven road the routes share.
3. **Trade-off** — how much CO₂ the green route saves, and what that costs in extra distance and time.

The poster answers in one sentence:
*"The greenest route shares **X%** of its roads with the shortest route and cuts
CO₂ by **Y%** for **Z%** more distance."*
If the green route barely differs, that is also a finding — it means distance
optimization is already close to carbon-optimal.

---

## 2. What the pathOS code actually does (constraints on the design)

Established by reading the codebase on 2026-11-28 (see commit this file lands in):

| Question | Answer | Source |
|---|---|---|
| D and T — one objective or two? | **Two separate** (distance matrix in km, duration matrix in min) | `matrix_builder.py:162-163`; OSRM `annotations=distance,duration` `app.py` |
| Solver exact or heuristic? | **Heuristic**: OR-Tools TSP (`PATH_CHEAPEST_ARC`+`GUIDED_LOCAL_SEARCH`) then 5-round Simulated Annealing | `route_optimizer.py:236-288, 68-109` |
| Deterministic for a fixed seed? | **Now yes for SA** (seeded), **not fully for TSP** (wall-clock time limit) | `route_optimizer.py` (seed added in finished PR #4) |
| Closed tour or open path? | **Open path** — start (index 0) and final stop (index n-1) are both fixed | `route_optimizer.py:34-36, 238-244` |
| Elevation used? | **Yes, optional** — ORS per-stop; falls back to 0 m if `ORS_API_KEY` unset | `matrix_builder.py:181-207, 316-337` |
| Time-dependent traffic? | **No** — OSRM static `driving` table; no departure-time input anywhere | `matrix_builder.py:167-174`, `app.py` payload |
| Solve time at n=40? | **~10 s per objective**, capped by `SOLVER_TIME_LIMIT`, *not* by n (benchmarked) | `route_optimizer.py:28`; now env-tunable |
| Leg routing with a different objective? | **No** — one OSRM profile; **geometry is fully determined by the stop order** | `app.py` route fetch (single `driving` profile) |

### Two consequences that reshape the original plan

1. **Geometry is fully set by the stop order.** Because every leg's road path comes
   from a single OSRM `driving` profile, two routes with the *same* order have
   *identical* geometry, and geometry differences come **only** from reordering.
   → **H2 folds into H1.** The counterfactual routes and the "reordering vs path
   choice" decomposition are **removed**. The "different leg objective" open
   question is **moot**. We keep **one** geometry measure — shared road length
   (Jaccard) — purely as a **description** of how much the different orders change
   the driven route, not as a tested hypothesis.
2. **No traffic model.** → the **departure-period factor is dropped** (design goes
   from 48 to 24 cells, before the deadline cut in §5).

---

## 3. Research questions (revised)

- **RQ1 — Ordering.** How often, and by how much, does the stop ordering differ between E and D / T?
- **RQ3 — Trade-off.** What CO₂ reduction does E deliver, and at what cost in distance and duration?
- **RQ2 — Geometry (descriptive only).** How much of the driven road do E and D / T share? Reported, not hypothesis-tested (it is a deterministic function of RQ1).

## 4. Hypotheses (revised)

| ID | Null H₀ | Alternative H₁ | Primary metric |
|----|---------|----------------|----------------|
| **H1** | E-vs-D ordering distance = noise floor | E-vs-D ordering distance > noise floor | Normalized Kendall τ distance |
| **H3** | CO₂(E) = CO₂(D) | CO₂(E) < CO₂(D) (ΔCO₂ < 0) | ΔCO₂ (%) |

Repeated with **T** in place of D. One-sided, α = 0.05, **Holm-corrected across the
family {H1·D, H1·T, H3·D, H3·T}**. (H2 removed — folded into H1.)

**Noise floor:** on a 15–20% subsample, run E twice with two SA seeds; the
self-deviation is the baseline H1 is tested against. (SA is the stochastic part;
TSP is near-stable at low `SOLVER_TIME_LIMIT`.)

---

## 5. Design — scoped to the Wed deadline

Full factorial was 48 cells / 1,200 instances (infeasible by Wed). **Frozen cut:**

| Factor | Study levels | Notes |
|--------|-------------|-------|
| Stop count n | **5, 10, 20, 40** | core factor |
| Region | **1 Ithaca box** (add a 2nd rural/hilly box only if Sunday pilot has time) | one frozen OSM extract |
| Vehicle | **1 profile: 9000 kg diesel** (matches existing fixtures/betas) | second profile = post-hoc stretch |
| Departure period | **dropped** | no traffic model |
| Sampling | half uniform, half clustered (2–4 clusters) | logged as covariate |

**Target:** ~**30 instances per stop-count = ~120 total** (pilot 20–30 first). Depot
and final stop fixed per instance (open-path requirement). Every instance is a JSON
holding seed, coords, depot, vehicle, and — importantly — **cached OSRM
matrices + geometry** so the Wednesday run does not depend on a live OSRM server.

**Cut for time (stated as limitations, not hidden):**
- **Monte Carlo K draws → dropped**; single deterministic physics evaluation. (Optional post-hoc: light K=20 speed jitter as a sensitivity check.)
- **Independent re-scoring (COPERT/MOVES) → dropped for v1.** This is the biggest validity threat (the physics model both *chooses* E and *scores* it). Flagged prominently on the poster; added back only if an issue-hour frees up.

---

## 6. Metrics

**Ordering (RQ1):** exact-match rate; normalized Kendall τ distance; adjacency
Jaccard (shared consecutive legs); mean position displacement. Reversed open paths
are **not** equivalent here (endpoints are fixed), so no reversal handling needed.

**Geometry (RQ2, descriptive):** length-weighted **segment Jaccard** = shared road
length / union road length, computed from OSRM `annotations=nodes` edge sequences
(exact, no map-matching — enabled in finished PR #4).

**Outcomes (RQ3):** ΔCO₂, Δdistance, Δduration (absolute and %), for E–D and E–T;
carbon efficiency of the detour (g CO₂ saved per extra km and per extra minute);
sign of ΔCO₂ per instance.

---

## 7. Protocol

1. **Freeze config:** pathOS commit (finished PR #4 merged), OSM/graph snapshot,
   ORS/elevation state, betas, vehicle profile, `SOLVER_TIME_LIMIT`, seed list.
2. **Generate instances:** write all ~120 instance JSONs from seeds *before* solving;
   pre-fetch and cache OSRM matrices + geometry into each JSON.
3. **Noise floor:** E twice (2 seeds) on the subsample.
4. **Main runs:** E / D / T per instance via `/optimize_route` with
   `compareObjectives: true` and a fixed `seed`. Log order, geometry (+ node IDs),
   per-route distance/duration/fuel/CO₂, solve time.
5. **Metrics:** compute all ordering + geometry + outcome metrics for E–D, E–T, D–T.
6. **Quality checks:** flag failed solves, unreachable stops, geometry fetch
   failures; report count and reason for every exclusion.
7. Output one tidy table: one row per instance × route-pair, factors + covariates +
   every metric as columns.

## 8. Statistical analysis

- Descriptives: median, IQR, mean with 95% bootstrap CI (10,000 resamples, clustered by region box), per metric, overall and by stop count.
- **H1:** one-sided Wilcoxon signed-rank on each instance's E–D ordering distance minus its same-objective (noise-floor) distance; effect size = rank-biserial.
- **H3:** one-sided Wilcoxon signed-rank on paired ΔCO₂; Hodges–Lehmann median shift + CI.
- Holm correction across {H1·D, H1·T, H3·D, H3·T}.
- Sensitivity (if time): bootstrap by instance vs by region box.

## 9. Poster deliverables

- **Hero:** one instance, E vs D overlaid, divergence stretches highlighted, both orderings' stop numbers.
- **Panel A:** Kendall τ + segment Jaccard distributions by stop count, noise-floor band shaded (RQ1 + RQ2).
- **Panel B:** scatter of Δdistance % vs ΔCO₂ % per instance, colored by sampling pattern (RQ3).
- **Headline table:** E–D and E–T metrics with 95% CIs.
- (Panel C from the original plan — reordering vs path-choice split — **removed**.)

## 10. Timeline (Sat → Wed)

| Day | Work |
|-----|------|
| **Sat 11-28** | ✅ Finish PR #4 (E/D/T + seed + tunable solver); ✅ freeze this plan |
| **Sun 11-29** | ✅ Core pipeline built: PR #4 merged; `generate_instances.py` (real OSRM path + `--from-fixtures`); `engine.py` (offline E/D/T); `metrics/` (ordering, geometry, outcomes); `run_study.py`; frozen `schema.py`. **Pilot ran end-to-end offline on the 10 `test_ten` fixtures → `results/pilot.csv` (30 rows). ✅ Issue 3 also completed early** (see §11). NOTE: the real ~120-instance generation against live OSRM has NOT run yet — do that when OSRM is up (`python generate_instances.py`). |
| **Mon–Tue 11-30/12-01** | 3 one-hour issues (split with partner), done by Tue EOD — see below |
| **Wed 12-02** | Run full ~120-instance batch (~minutes with cached data), generate final figures + table, drop into poster, submit by 11:59 pm |

**3 one-hour issues (Mon–Tue):**
1. **Stats** — `analysis.py`: bootstrap CIs, Wilcoxon H1/H3, Holm, headline numbers.
2. **Figures** — `figures.py`: hero map + Panel A + Panel B + table from the results table.
3. **Robustness/QC** — make TSP deterministic (swap wall-clock `time_limit` for a `solution_limit`), run noise-floor subsample, add quality-check/exclusion logging.

## 11. Threats to validity & limitations

- **Circularity (biggest):** the physics model chooses *and* scores E. v1 does not
  re-score with an independent model — stated plainly on the poster.
- **Single region / single vehicle:** results scoped to one Ithaca box + a 9000 kg
  diesel; stated as scope, not generalized.
- **Heuristic solver:** SA is seeded and the TSP stage is now deterministic too
  (stops on `SOLVER_SOLUTION_LIMIT`, not wall-clock — Issue 3A; verified
  byte-identical over repeated runs on all 10 fixtures). **Matched-effort check
  (Issue 3B):** eco gets TSP+SA while D/T get TSP only, which is fair *only if*
  TSP already solves the linear distance/duration objectives to optimum. On
  `test_ten` the TSP result matched the brute-force optimum with a **0.000 % gap
  on all 10 instances**, so D and T need no SA and the eco-only SA asymmetry is
  justified rather than a bias in E's favor. (Re-run `checks/solver_checks.py`
  if the solver settings change.)
- **Geometry = f(order):** by construction geometry deviation cannot exceed what
  reordering produces; segment Jaccard is descriptive only.
- **No Monte Carlo / no traffic:** expected values are single-point, free-flow.

## 12. Layout

```
studies/route-deviation/
  PLAN.md              # this file (pre-registration)
  config/              # frozen config + seed list
  generate_instances.py
  run_study.py         # calls /optimize_route compareObjectives=true
  metrics/             # ordering, geometry, outcomes
  analysis.py          # stats (issue 1)
  figures.py           # poster figures (issue 2)
  fixtures/            # smoke set (reuse backend/testing + explore sample response)
  instances/  results/ # gitignored (regenerable)
```

**Reusable smoke set (last semester):** `backend/testing/test_ten/` (10 known-answer
instances, n=5–10, with brute-force optima) for offline optimizer/metric tests;
real Ithaca coordinate sets in `backend/testing/calculate_sample_savings.py` (16
stops) and `backend/testing/unit_test.py` (~15 stops), plus
`frontend/src/app/explore/sampleRouteResponse.json` (15-stop full response) for the
end-to-end smoke set.
