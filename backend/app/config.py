"""
Central configuration file for the TSP route optimizer.
Holds all constants and server settings.
"""

import os
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

# === SERVER SETTINGS ===
FLASK_HOST = '0.0.0.0'
FLASK_PORT = int(os.environ.get('PORT', 8000))
OSRM_HOST = os.environ.get('OSRM_HOST', "http://127.0.0.1:5000")
OSRM_WAKE_URL = os.environ.get('OSRM_WAKE_URL', None)
OSRM_WAKE_SECRET = os.environ.get('OSRM_WAKE_SECRET', None)

# ORS API key for elevation queries (optional — falls back to 0 m if unset)
ORS_API_KEY = os.environ.get('ORS_API_KEY', None)

# Deterministic stop for the TSP solver: cap on the NUMBER OF SOLUTIONS the search
# produces, not wall-clock. GUIDED_LOCAL_SEARCH emits a steady stream of solutions,
# so this limit is always reached and the stopping point no longer depends on CPU
# speed — the same stops always come back in the same order (needed for the
# route-deviation study's reproducibility). At n<=40 a limit of ~100 reaches the
# optimum with margin in well under a second.
SOLVER_SOLUTION_LIMIT = int(os.environ.get('SOLVER_SOLUTION_LIMIT', 100))

# Safety backstop only (seconds). Should never bind for n<=40 now that
# SOLVER_SOLUTION_LIMIT is the real stop; kept so a pathological instance can't
# hang the server. Set lower only if you need a hard cap.
SOLVER_TIME_LIMIT = int(os.environ.get('SOLVER_TIME_LIMIT', 30))