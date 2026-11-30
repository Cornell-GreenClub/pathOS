"""
Ordering metrics (RQ1) — how differently two routes SEQUENCE the same stops.

Every function takes two orderings `a` and `b`: each is a list of stop indices,
both permutations of the same set, both open paths sharing the same fixed first
and last stop. The fixed endpoints always agree, so they add no "difference" —
the metrics reflect how the middle stops are shuffled.
"""
from math import comb


def exact_match(a, b):
    """True if the two routes visit stops in exactly the same order."""
    return list(a) == list(b)


def kendall_tau_distance(a, b):
    """Count stop PAIRS whose relative order flips between a and b.

    For every pair of stops, do both routes agree on which comes first? Each
    disagreement adds 1. Range 0 .. C(n,2).
    """
    pos_b = {v: i for i, v in enumerate(b)}
    seq = [pos_b[v] for v in a]
    n = len(seq)
    inv = 0
    for i in range(n):
        for j in range(i + 1, n):
            if seq[i] > seq[j]:
                inv += 1
    return inv


def kendall_tau_normalized(a, b):
    """Kendall tau distance scaled to [0,1]. 0 = identical order, 1 = fully reversed."""
    n = len(a)
    denom = comb(n, 2)
    return (kendall_tau_distance(a, b) / denom) if denom else 0.0


def adjacency_jaccard(a, b):
    """Share of directed consecutive legs (stop -> next stop) the routes have in common.

    1.0 = every leg is shared, 0.0 = no leg in common. Jaccard = shared / union.
    """
    legs_a = set(zip(a[:-1], a[1:]))
    legs_b = set(zip(b[:-1], b[1:]))
    union = legs_a | legs_b
    return (len(legs_a & legs_b) / len(union)) if union else 1.0


def mean_position_displacement(a, b):
    """Average number of positions a stop moves between the two orders."""
    pos_b = {v: i for i, v in enumerate(b)}
    n = len(a)
    return (sum(abs(i - pos_b[v]) for i, v in enumerate(a)) / n) if n else 0.0


def all_ordering_metrics(a, b):
    """Convenience: every ordering metric as a dict (keys match schema.COLUMNS)."""
    return {
        "exact_match": exact_match(a, b),
        "kendall_tau_norm": kendall_tau_normalized(a, b),
        "adjacency_jaccard": adjacency_jaccard(a, b),
        "mean_pos_disp": mean_position_displacement(a, b),
    }
