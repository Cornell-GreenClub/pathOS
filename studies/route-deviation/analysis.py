# studies/route-deviation/analyze.py
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from schema import COLUMNS  # noqa: F401  (confirms the schema is importable)

PAIRS = ["E-D", "E-T"]
RANDOM_SEED = 20261201

def holm(pvals):
    """Return Holm-adjusted p-values in the same order as the input list."""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj, running = [0.0] * m, 0.0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * pvals[i])
        adj[i] = min(1.0, running)
    return adj


def mean_ci(x):
    x = np.asarray(x, dtype=float)
    if len(x) < 2 or np.allclose(x, x[0]):
        m = float(np.mean(x)) if len(x) else None
        return [m, m]
    r = stats.bootstrap((x,), np.mean, confidence_level=0.95, n_resamples=10000, random_state=RANDOM_SEED)
    return [float(r.confidence_interval.low), float(r.confidence_interval.high)]

def median_ci(x):
    x = np.asarray(x, dtype=float)
    if len(x) < 2 or np.allclose(x, x[0]):
        m = float(np.median(x)) if len(x) else None
        return [m, m]
    r = stats.bootstrap((x,), np.median, confidence_level=0.95,
                        n_resamples=10000, random_state=RANDOM_SEED,
                        method="percentile")
    return [float(r.confidence_interval.low), float(r.confidence_interval.high)]


def summarize(x):
    x = np.asarray(x, dtype=float)
    if len(x) == 0:
        return {"median": None, "ci95": [None, None]}
    return {"median": float(np.median(x)), "ci95": median_ci(x)}


def safe_wilcoxon(x, alternative):
    """One-sided Wilcoxon; NaN if there's nothing to test (all zeros / empty)."""
    x = np.asarray(x, dtype=float)
    if len(x) == 0 or np.allclose(x, 0):
        return float("nan")
    try:
        return float(stats.wilcoxon(x, alternative=alternative).pvalue)
    except ValueError:
        return float("nan")

def hodges_lehmann(x):
    """One-sample Hodges–Lehmann estimate: median of the Walsh averages
    (x_i + x_j)/2 over all i <= j. This is the shift the Wilcoxon signed-rank
    test localizes, so it is the effect size that matches H3."""
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return float("nan")
    i, j = np.triu_indices(len(x))          # i <= j, includes the x_i themselves
    return float(np.median((x[i] + x[j]) / 2.0))

def _signed_rank_null(n):
    """Exact null pmf of W+ for n nonzero, untied differences, via the
    generating product prod_{r=1..n}(1 + z**r)."""
    poly = np.array([1.0])
    for r in range(1, n + 1):
        nxt = np.zeros(len(poly) + r)
        nxt[:len(poly)] += poly
        nxt[r:] += poly
        poly = nxt
    return poly / poly.sum()


def hl_shift_ci(x, alpha=0.05):
    """H-L shift + exact distribution-free signed-rank CI. The interval is
    [W_(k), W_(M+1-k)] over the M = n(n+1)/2 sorted Walsh averages, where k is
    the largest rank whose interval has >= 1-alpha exact coverage. Needs n >= 6
    for a 95% interval. Returns (estimate, [lo, hi], achieved_coverage_or_None)."""
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    n = len(x)
    est = hodges_lehmann(x)
    if n < 6:
        return est, [est, est], None
    i, j = np.triu_indices(n)
    w = np.sort((x[i] + x[j]) / 2.0)
    M = len(w)
    pmf = _signed_rank_null(n)
    cdf = np.cumsum(pmf)
    k, cover = None, None
    for cand in range(1, M // 2 + 1):
        cov = cdf[M - cand] - (cdf[cand - 1] - pmf[cand - 1])
        if cov >= 1 - alpha:
            k, cover = cand, float(cov)
    if k is None:                           # unreachable for n >= 6
        return est, [float(w[0]), float(w[-1])], None
    return est, [float(w[k - 1]), float(w[M - k])], cover

def rank_biserial(x):
    """Matched-pairs rank-biserial correlation for the one-sided signed-rank test:
    r = (W+ - W-) / (W+ + W-) over the nonzero differences, in [-1, 1]. The effect
    size that pairs with H1's Wilcoxon. +1 => differences consistently positive."""
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    x = x[x != 0]                         # signed-rank drops zero differences
    if len(x) == 0:
        return float("nan")
    ranks = stats.rankdata(np.abs(x))     # ranks of |diff|; ties get average ranks
    w_plus = ranks[x > 0].sum()
    w_minus = ranks[x < 0].sum()
    total = w_plus + w_minus
    return float((w_plus - w_minus) / total)

def descriptives(df, metric):
    q1, q3 = df[metric].quantile([0.25, 0.75])
    lo, hi = mean_ci(df[metric])
    return (f"median={df[metric].median():.3f}  IQR=[{q1:.3f}, {q3:.3f}]  "
            f"mean={df[metric].mean():.3f}  CI95=[{lo}, {hi}]")


def main(csv_path: Path):
    run = csv_path.stem
    df = pd.read_csv(csv_path)
    df = df[df["excluded"].astype(str).str.lower() != "true"]
    floor = pd.read_csv(csv_path.with_name(f"{run}_noise_floor.csv"))
    df = df.merge(floor[["instance_id", "kendall_tau_self"]], on="instance_id", how="left")

    metrics = ["kendall_tau_norm", "d_co2_pct", "d_distance_pct", "d_duration_pct"]

    # ---- descriptives (console only), overall and by n ----
    for pair in PAIRS + ["D-T"]:
        d = df[df["pair"] == pair]
        print(f"\n=== {pair} (n_rows={len(d)}) ===")
        for m in metrics:
            print(f"  {m:18s} overall: {descriptives(d, m)}")
            for n_val, g in d.groupby("n"):
                print(f"  {'':18s} n={n_val}: {descriptives(g, m)}")

    # ---- tests ----
    raw, keys, pairs_out = [], [], {}
    for pair in PAIRS:
        d = df[df["pair"] == pair]
        h1_diff = (d["kendall_tau_norm"] - d["kendall_tau_self"]).dropna()
        h1 = safe_wilcoxon(h1_diff, "greater")
        h1_rb = rank_biserial(h1_diff)
        h3 = safe_wilcoxon(d["d_co2_kg"], "less")
        hl_est, hl_ci, hl_cov = hl_shift_ci(d["d_co2_kg"])
        raw += [h1, h3]
        keys += [(pair, "h1_p_holm"), (pair, "h3_p_holm")]
        pairs_out[pair] = {
            "co2_pct": summarize(d["d_co2_pct"]),
            "h1_rank_biserial": h1_rb,
            "h3_hl_shift_kg": hl_est,
            "h3_hl_ci95_kg": hl_ci,
            "h3_hl_coverage": hl_cov,
            "distance_pct": summarize(d["d_distance_pct"]),
            "duration_pct": summarize(d["d_duration_pct"]),
            "kendall_tau_norm": summarize(d["kendall_tau_norm"]),
        }

    # Holm across the 4 tests, skipping untestable (NaN) ones
    ok = [i for i, p in enumerate(raw) if not np.isnan(p)]
    adj_ok = holm([raw[i] for i in ok])
    adj = [float("nan")] * len(raw)
    for i, a in zip(ok, adj_ok):
        adj[i] = a
    for (pair, key), v in zip(keys, adj):
        pairs_out[pair][key] = None if np.isnan(v) else float(v)

    print("\n=== Holm-adjusted one-sided p-values ===")
    for (pair, key), r, a in zip(keys, raw, adj):
        print(f"  {pair} {key}: raw={r}  holm={a}"
              + ("   [SKIPPED: zero variance / no data]" if np.isnan(r) else ""))

    print("\n=== H3 effect size — Hodges–Lehmann shift on paired ΔCO2 (kg) ===")
    for pair in PAIRS:
        o = pairs_out[pair]
        cov = o["h3_hl_coverage"]
        cov_s = f"exact {cov:.1%}" if cov is not None else "n<6, point only"
        print(f"  {pair}: {o['h3_hl_shift_kg']:+.4f} kg  "
              f"95% CI [{o['h3_hl_ci95_kg'][0]:+.4f}, {o['h3_hl_ci95_kg'][1]:+.4f}]  ({cov_s})")

    result = {
        "meta": {"config_id": "rd-v1-frozen-2026-11-29",
                 "source": csv_path.name,
                 "n_instances": int(df["instance_id"].nunique())},
        "pairs": pairs_out,
    }
    out_path = csv_path.with_name(f"{run}_stats.json")
    with open(out_path, "w") as f:
        json.dump(result, f, indent=2)
    print(f"\nWrote {out_path}")

    # ---- poster fills (E vs D) ----
    ed = pairs_out["E-D"]
    print("\nPOSTER FILLS (E vs D):")
    print(f"  CO2 cut:        {ed['co2_pct']['median']}%  CI95 {ed['co2_pct']['ci95']}")
    print(f"  Extra distance: {ed['distance_pct']['median']}%  CI95 {ed['distance_pct']['ci95']}")
    print(f"  CO2 shift (H-L): {ed['h3_hl_shift_kg']:+.4f} kg  CI95 "
          f"[{ed['h3_hl_ci95_kg'][0]:+.4f}, {ed['h3_hl_ci95_kg'][1]:+.4f}]")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "results/pilot.csv"))