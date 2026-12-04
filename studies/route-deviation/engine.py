"""
engine.py — the study's measurement engine (offline E / D / T solve).

For one instance that already carries CACHED matrices, this produces the three
routes exactly the way the /optimize_route endpoint's `compareObjectives` block
does, but with no running Flask server and no live OSRM:

    E (eco)      = RouteOptimizer.optimize_route   (TSP on the fuel matrix + 5 SA rounds)
    D (distance) = RouteOptimizer._solve_tsp(distance_matrix)
    T (duration) = RouteOptimizer._solve_tsp(duration_matrix)

Each route is then scored with the SAME formulas the endpoint uses
(see app.py `_evaluate_ordering`):
    distance_km  = sum of the distance matrix along the order
    duration_min = sum of the duration matrix along the order
    fuel_l       = RouteOptimizer._route_cost(...) * fuel_correction
    co2_kg       = fuel_l * co2_kg_per_liter[fuel_type]

Because the matrices are cached, the whole thing is reproducible and depends on
neither OSRM nor the network — which is the property the study needs on run day.
"""
import sys
from pathlib import Path

# Make the backend optimizer importable (engine reuses the real solver, so the
# study measures the same code the product ships).
_BACKEND_APP = Path(__file__).resolve().parent.parent.parent / "backend" / "app"
if str(_BACKEND_APP) not in sys.path:
    sys.path.insert(0, str(_BACKEND_APP))

from route_optimizer import RouteOptimizer  # noqa: E402


def make_optimizer(solution_limit=100, time_limit_seconds=30):
    """Build a RouteOptimizer with the study's (deterministic) solver settings."""
    return RouteOptimizer({
        "SOLVER_SOLUTION_LIMIT": solution_limit,
        "SOLVER_TIME_LIMIT": time_limit_seconds,
    })


def _route_distance(order, matrix):
    return sum(matrix[order[i]][order[i + 1]] for i in range(len(order) - 1))


def evaluate_order(order, inst, optimizer):
    """Score one stop order into distance/duration/fuel/CO2 (endpoint formulas)."""
    m = inst["matrices"]
    weights = {int(k): v for k, v in inst["weights_by_index"].items()}
    fuel_raw = optimizer._route_cost(
        order,
        m["distance_km"], m["elevation_m"], m["speed_kmh"],
        weights, inst["betas"], inst["vehicle_weight_kg"],
    )
    fuel_l = fuel_raw * inst["fuel_correction"]
    co2 = fuel_l * inst["co2_kg_per_liter"]
    return {
        "order": list(order),
        "distance_km": round(_route_distance(order, m["distance_km"]), 4),
        "duration_min": round(_route_distance(order, m["duration_min"]), 4),
        "fuel_l": round(fuel_l, 6),
        "co2_kg": round(co2, 6),
    }


def solve_instance(inst, optimizer, seed):
    """Solve E, D, T for one instance. Returns {'eco':..,'distance':..,'duration':..}
    (each the evaluate_order dict) or raises if the solver fails."""
    m = inst["matrices"]
    labels = inst["labels"]
    weights = {int(k): v for k, v in inst["weights_by_index"].items()}

    eco_order = optimizer.optimize_route(
        fuel_matrix=m["fuel"],
        distance_matrix=m["distance_km"],
        elevation_matrix=m["elevation_m"],
        speed_matrix=m["speed_kmh"],
        weights=weights,
        betas=inst["betas"],
        base_vehicle_kg=inst["vehicle_weight_kg"],
        location_names=labels,
        seed=seed,
    )
    distance_order = optimizer._solve_tsp(m["distance_km"], labels)
    duration_order = optimizer._solve_tsp(m["duration_min"], labels)
    if not eco_order or not distance_order or not duration_order:
        raise RuntimeError("solver returned empty route")

    return {
        "eco":      evaluate_order(eco_order, inst, optimizer),
        "distance": evaluate_order(distance_order, inst, optimizer),
        "duration": evaluate_order(duration_order, inst, optimizer),
    }
