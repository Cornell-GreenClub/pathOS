# Route-Deviation Study — Findings

*Does optimizing stop order for CO₂ produce routes that differ from — and emit less than — distance- or time-minimized routes?*

**Config:** `rd-v1-frozen-2026-11-29` · **Run:** 120 instances, Ithaca NY · **Date:** 2026-12-02

---

## TL;DR

- **Eco-routing reorders stops significantly** versus *both* the shortest-distance and the fastest-time baseline — more than the route solver's own run-to-run noise (H1 supported for both, Holm *p* ≤ 2×10⁻⁴).
- **The carbon payoff depends entirely on the baseline:**
  - **vs. shortest distance — negligible.** Median CO₂ change ≈ **0%** (Hodges–Lehmann shift **−7 g/route**). Shortest-distance routing is *already* close to fuel-optimal here.
  - **vs. fastest time — substantial.** Median CO₂ cut **−0.47%** (up to **−1.46%** at 40 stops), Hodges–Lehmann shift **−316 g/route**, Holm *p* ≈ 1.6×10⁻¹³.
- **Interpretation / platform weakness:** PathOS's eco layer delivers real emissions savings against *time*-optimized navigation (the common default), but adds little over a planner that already minimizes distance. See *Limitations* — this run used **zero elevation data**, which likely understates the eco-vs-distance gap in hilly Ithaca.

---

## Headline results

All tests are one-sided Wilcoxon signed-rank, Holm-corrected across the pre-registered family {H1·D, H1·T, H3·D, H3·T}, α = 0.05.

| Hypothesis | Contrast | Claim | Holm *p* | Effect size | Verdict |
|---|---|---|---|---|---|
| **H1·D** | Eco vs Distance | Stop order differs beyond solver noise | 4.8×10⁻⁴ | rank-biserial **+1.00** | ✅ Supported |
| **H1·T** | Eco vs Time | Stop order differs beyond solver noise | 2.0×10⁻⁴ | rank-biserial **+1.00** | ✅ Supported |
| **H3·D** | Eco vs Distance | Eco emits less CO₂ | 3.0×10⁻⁵ | H-L **−0.007 kg**, 95% CI [−0.017, −0.001] | ✅ Significant but **negligible** |
| **H3·T** | Eco vs Time | Eco emits less CO₂ | 1.6×10⁻¹³ | H-L **−0.316 kg**, 95% CI [−0.473, −0.189] | ✅ Significant and **substantial** |

> **Reading the H1 effect size:** rank-biserial **+1.00** means *perfect directional consistency* — every instance that reordered at all reordered *away* from its noise baseline, never toward it. It describes **direction, not magnitude**; read it alongside the median Kendall τ below for how *much* the orders differ.

### Descriptive distributions — median [IQR]

| Metric | Eco vs Distance (E–D) | Eco vs Time (E–T) |
|---|---|---|
| Normalized Kendall τ (ordering) | 0.000 [0.000, 0.045] | 0.051 [0.000, 0.175] |
| Δ CO₂ (%) | 0.00 [−0.12, 0.00] | −0.47 [−2.63, 0.00] |
| Δ Distance (%) | 0.00 [0.00, 0.01] | −0.10 [−1.65, 0.00] |
| Δ Duration (%) | 0.00 [0.00, 0.28] | 0.40 [0.00, 2.07] |

*Convention: deltas are Eco − Baseline. Negative Δ CO₂ / Δ Distance = eco is lower (better); positive Δ Duration = eco takes longer.*

**The effect grows with route size.** Eco vs Distance Kendall τ median rises 0.000 → 0.011 → 0.030 across n = 5 → 20 → 40 stops; Eco vs Time CO₂ cut deepens from −0.47% overall to **−1.46% at 40 stops**.

### Where eco actually helps vs. shortest distance (n = 120 route pairs)

| Outcome | Count | Meaning |
|---|---|---|
| **No gain** | 69 | Eco ≈ distance route — no CO₂ change |
| **Trade-off** | 43 | Eco cuts CO₂ but drives farther |
| **Free win** | 8 | Eco cuts CO₂ *and* distance |

> **More than half of all routes (69/120) get zero CO₂ benefit** from eco-optimization over simple distance-minimization. This is the core weakness finding.

---

## What we tested (design)

- **Instances:** 120 total — 4 stop counts {5, 10, 20, 40} × 30 each — sampled within the Ithaca box (lat 42.40–42.48, lng −76.55 to −76.45), uniform and clustered placements.
- **Three stop orderings per instance:**
  - **E (eco):** simulated annealing minimizing a physics-based fuel/CO₂ model.
  - **D (distance):** TSP minimizing driving distance.
  - **T (time):** TSP minimizing driving duration.
  - Contrasts: E–D, E–T (pre-registered), D–T (context).
- **Metrics:** normalized Kendall τ (ordering divergence), Δ CO₂ (kg, primary; %), Δ distance, Δ duration; segment Jaccard (road overlap — *not computed this run*, see below).
- **Noise floor:** eco solved twice (SA seeds 101 / 202) on a 20% subsample (24 instances) → `kendall_tau_self`, the baseline H1 is tested against. H1 is therefore an **n = 24 paired** test; H3 uses the **full n = 120**.
- **Statistics:** one-sided Wilcoxon signed-rank; Holm correction across the 4-test family; effect sizes = matched-pairs rank-biserial (H1) and Hodges–Lehmann shift with an exact distribution-free signed-rank CI (H3); descriptive CIs via seeded bootstrap.

---

## Figures

*(Export the corrected figures after the `median_ci` fix and copy them into `poster_assets/`.)*

**Headline table — median route differences, both contrasts**

![Headline table](poster_assets/headline_table.png)

**Panel A — ordering divergence by stop count (Eco vs Distance)**

![Panel A](poster_assets/panel_a.png)

**Panel B — CO₂ vs distance trade-off, every Eco-vs-Distance route**

![Panel B](poster_assets/panel_b.png)

**Hero — eco vs shortest-distance stop order (schematic)**

![Hero map](poster_assets/hero_map.png)

---

## Limitations & future work

1. **Zero elevation data (key confound).** This run carried **no elevation** (OpenRouteService not configured → every elevation = 0 m), so the fuel model's elevation term (`Elev_x_Weight`) contributed nothing. In hilly Ithaca, elevation is a plausible driver of eco-vs-distance divergence — so the near-null E–D result is likely an **underestimate**. **First next step:** re-run with real elevation; if E–D stays null, "distance is already a strong CO₂ proxy" becomes a robust conclusion.
2. **Segment Jaccard (RQ2) not computed.** Instance generation fetched only the OSRM *Table* API (matrices). Road geometry and segment overlap are obtainable for free from the OSRM *Route* API (`/route?geometries=geojson&annotations=nodes`) — **deferred, not blocked.**
3. **Model structure favors distance by construction.** The fitted coefficients make fuel track distance closely (distance ≫ speed² ≫ elevation×weight terms), so eco only diverges where speed or elevation vary a lot. Worth testing hillier regions, mixed highway/local speeds, heavier loads, and larger routes.
4. **The real lever is the baseline.** Eco's meaningful savings are against *time*-optimized routing (the navigation-app default), not distance-optimized. Deployment value concentrates where "fastest route" is the status quo.
5. **Model version skew (minor).** The fuel model was pickled under scikit-learn 1.6.1 and loaded under 1.9.1 (coefficients are plain arrays → low risk). Pin `scikit-learn==1.6.1` for a clean reproducible artifact.

---

## Reproducibility

```bash
# OSRM via the free public demo server (no key required)
export OSRM_HOST=https://router.project-osrm.org
python generate_instances.py              # 120 instances -> ./instances/
python run_study.py --source instances    # solves E/D/T off cached matrices -> results/results.csv
python analysis.py results/results.csv     # stats -> results/results_stats.json
```

- **Config:** `config/study_config.json`, id `rd-v1-frozen-2026-11-29`.
- **Determinism:** frozen sampling seeds; TSP is deterministic (solution-count stop); SA noise characterized by the seed-101/202 noise floor; bootstrap CIs seeded (`RANDOM_SEED = 20261201`).
- **Pipeline:** `generate_instances.py` → `run_study.py` → `analysis.py`; figures via `figures.py` (Issue #10).
