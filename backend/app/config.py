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

# Solver time budget (seconds) per TSP solve. Lower = faster and more reproducible.
# GUIDED_LOCAL_SEARCH consumes the whole budget regardless of n, so this is the
# dominant cost of a solve. At n<=40 the solver reaches near-optimal in well under
# a second, so batch studies can set SOLVER_TIME_LIMIT=1 to stay tractable.
SOLVER_TIME_LIMIT = int(os.environ.get('SOLVER_TIME_LIMIT', 10))