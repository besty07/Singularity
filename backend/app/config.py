"""All tunable constants. No magic numbers elsewhere (PRD references in comments)."""
from __future__ import annotations

import os
from datetime import timedelta, timezone
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    """Read KEY=VALUE lines from goldenroute/.env (git-ignored) without overriding real environment variables."""
    f = BASE_DIR.parent / ".env"
    if not f.exists():
        return
    for line in f.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()
DATA_DIR = BASE_DIR / "data"
ROUTES_CACHE_DIR = DATA_DIR / "routes_cache"
DB_PATH = Path(os.environ.get("GR_DB_PATH", str(DATA_DIR / "goldenroute.db")))
FRONTEND_DIST = BASE_DIR.parent / "frontend" / "dist"

# --- Time ------------------------------------------------------------------
IST = timezone(timedelta(hours=5, minutes=30))  # India has no DST; avoids tzdata dependency
GLOBAL_SEED = 42  # PRD/agent 3.1: simulator + impact simulator seed

# --- Matching (PRD 5.2) ------------------------------------------------------
P_READY_THRESHOLD = 0.35        # hard filter 2: "probably true"
P_READY_RELAXED = 0.15          # relaxation step 2
TIE_WINDOW_MIN = 2.0            # tie-break window
REDIRECT_HANDLING_MIN = 8.0     # T_redirect handling time
DOOR_TIME_MIN = 3.0             # T_door
WINDOW_MIN = 60.0               # max acceptable ETA window (hard filter 4)
HYSTERESIS_MIN = 4.0            # redirect hysteresis (PRD 8.2)
ROUTE_RISK_PENALTY_MIN = 15.0   # PRD 7: all alternatives blocked -> deprioritised
TOP_N = 3
CONF_HIGH_P = 0.85              # PRD 5.2 confidence bands
CONF_MEDIUM_P = 0.60

# --- Readiness (PRD 6.1) --------------------------------------------------------
TIER_P0_TRUE = {"A": 0.95, "B": 0.85}   # p0 if resource available
TIER_P0_FALSE = 0.05                    # p0 if resource unavailable
TIER_HALF_LIFE_MIN = {"A": 10.0, "B": 20.0}
STALE_HALF_LIVES = 2.0          # older than N half-lives -> shown as PREDICTED
BED_PRIOR_EXPONENT = 1.0        # bed resources use the occupancy prior directly
STAFF_PRIOR_EXPONENT = 0.5      # staffing/equipment resources: prior ** 0.5 (documented assumption)
PRIOR_NUDGE = 0.03              # outcome learning step (agent 3.4)
PRIOR_MIN = 0.2
PRIOR_ADJ_LIMIT = 0.4           # bound on accumulated learning adjustment
PRIOR_MAX = 0.9
PRIOR_BMC_RANGE = (0.45, 0.60)  # agent 3.4
PRIOR_PVT_RANGE = (0.60, 0.75)
PRIOR_PEAK_HOURS = ((10, 14), (18, 22))
PRIOR_PEAK_DELTA = -0.05
PRIOR_OFFPEAK_DELTA = 0.02

# --- ETA (PRD 7) ------------------------------------------------------------------
CORRIDOR_BOOST = 0.20
PEAK_CONGESTION_MIN = 1.6       # congestion >= this counts as a "peak" for corridor boost / band
CORRIDOR_BUFFER_M = 600.0
RAIN_FACTORS = {0: 1.0, 1: 1.15, 2: 1.35, 3: 1.35}
RAIN_CLOSED_LEVEL = 3           # flood zones excluded at this level
FLOOD_PENALTY_MIN = 6.0         # per intersected zone at rain level 2
AMBULANCE_PRIORITY = 0.75
BAND_PEAK = 0.20
BAND_OFFPEAK = 0.10
ROAD_FACTOR = 1.4               # fallback: haversine x 1.4
BASE_SPEED_KMH = 28.0           # fallback base free-flow speed
FLOOD_RADIUS_M = 400.0
PROJ_LAT0 = 19.07               # equirectangular projection origin (near Mumbai)
PROJ_LNG0 = 72.87
M_PER_DEG_LAT = 110_540.0
M_PER_DEG_LNG_EQ = 111_320.0
EARTH_RADIUS_KM = 6371.0088
OSRM_URL = os.environ.get("GR_OSRM_URL", "https://router.project-osrm.org")
OSRM_ENABLED = os.environ.get("GR_OSRM", "1") == "1"
WEATHER_ENABLED = os.environ.get("GR_WEATHER", "1") == "1"   # Open-Meteo live weather (no key)
OSM_ENABLED = os.environ.get("GR_OSM", "1") == "1"            # Overpass (hospitals) + Nominatim (place names)
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
OVERPASS_TIMEOUT_S = 90.0                                      # the full-city query takes ~50 s; only run by the cache script/background refresh
NOMINATIM_URL = "https://nominatim.openstreetmap.org/reverse"
OSM_USER_AGENT = "GoldenRoute-demo/1.0 (hackathon prototype)"   # generic: no personal contact details
OSM_BBOX = (18.85, 72.75, 19.35, 73.15)                        # south, west, north, east
OSM_CACHE_TTL_S = 7 * 24 * 3600.0
OSM_MATCH_M = 500.0                                            # seed hospital counts as "matching OSM" within this distance
GEOCODE_DECIMALS = 3                                           # ~110 m cache cells
GEOCODE_MIN_GAP_S = 1.1                                        # Nominatim usage policy: max 1 request per second
TOMTOM_KEY = os.environ.get("GR_TOMTOM_KEY", "")               # optional; enables live traffic
TRAFFIC_CACHE_S = 300.0
TRAFFIC_FACTOR_MIN, TRAFFIC_FACTOR_MAX = 1.0, 3.0
TRAFFIC_PROBES = (   # (name, from lat/lng, to lat/lng): corridors sampled for the citywide live factor
    ("Bandra-Andheri (WEH)", (19.0596, 72.8295), (19.1136, 72.8697)),
    ("Ghatkopar-Mulund (LBS)", (19.0860, 72.9080), (19.1726, 72.9425)),
    ("Sion-Chembur", (19.0390, 72.8619), (19.0522, 72.8994)),
    ("Dadar-Colaba", (19.0178, 72.8478), (18.9067, 72.8147)),
)
OSRM_TIMEOUT_S = 2.5
OSRM_FAIL_COOLDOWN_S = 60.0     # circuit breaker after a failed call
ROUTE_KEY_DECIMALS = 4
ROUTE_SNAP_M = 300.0            # origin within this distance of a demo start uses its cached route
ROUTE_MAX_POINTS = 160          # simplify polylines sent to clients
ESTIMATED_LATERAL_OFFSET = 0.10  # lateral offset (fraction of length) for estimated alternatives

# --- Pre-alert / realtime (PRD 8) -------------------------------------------------------
ACK_TIMEOUT_S = 60
LOCATION_PING_S = 15
PREALERT_UPDATE_S = 30
ETA_DRIFT_S = 60
T_MINUS_MIN = 5.0
UNACK_SCAN_S = 1.0
FAMILY_TOKEN_TTL_H = 6.0
DECLINE_REASONS = ("ICU full", "Specialist unavailable", "Equipment down", "Other")
OVERRIDE_REASONS = ("Patient preference", "Known hospital history", "Hospital called back", "Road report", "Other")
CASE_CODE_PREFIX = "GR-"
CASE_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"

# --- Privacy (PRD 9.2) -------------------------------------------------------------------------
PURGE_AFTER_HOURS = float(os.environ.get("GR_PURGE_AFTER_HOURS", "24"))
PURGE_INTERVAL_S = 60.0
DEMO_MODE = True  # exposes the demo family link endpoint

# --- Simulator (agent 3.4) -------------------------------------------------------------------------
SIM_TICK_S = 1.0
TIER_A_TICK_S = (5, 15)
TIER_A_LAG_S = (5, 15)
TIER_B_REFRESH_S = (300, 600)
FLIP_DOWN_P = 0.02
FLIP_UP_P = 0.10
VENT_RATIO = 0.6
SIM_REEVAL_S = 10.0             # how often active cases are re-evaluated for redirects

# --- Impact simulator (agent 5) ----------------------------------------------------------------------
IMPACT_DEFAULT_N = 100
IMPACT_MAX_N = 1000
IMPACT_CASE_WEIGHTS = {"cardiac": 25, "stroke": 20, "trauma": 25, "obstetric": 15, "breathing": 10, "other": 5}
IMPACT_MAX_REDIRECTS = 3
IMPACT_MAX_NEAREST_KM = 25.0
IMPACT_WARMUP_TICKS = 120       # world snapshot warm-up (ticks of the readiness simulator)
MUMBAI_POLYGON = [  # (lat, lng) approximate land outline Mumbai-Thane-Navi Mumbai
    (18.905, 72.815), (18.990, 72.805), (19.100, 72.815), (19.270, 72.840), (19.270, 73.000),
    (19.150, 73.080), (19.020, 73.080), (18.980, 73.000), (18.990, 72.900), (18.930, 72.860),
]

# --- Domain enums ------------------------------------------------------------------------------------------
CASE_TYPES = ("cardiac", "stroke", "trauma", "obstetric", "breathing", "other")
SEVERITIES = ("critical", "serious")
TIERS = ("A", "B", "C")
AGE_BANDS = ("0-5", "5-15", "15-30", "30-50", "50-60", "60-75", "75+")
SEXES = ("M", "F", "O")
ACTIVE_CASE_STATUSES = ("CREATED", "RECOMMENDED", "EN_ROUTE", "REDIRECTED")
MUMBAI_BBOX = (18.80, 19.40, 72.70, 73.20)  # lat_min, lat_max, lng_min, lng_max for coordinate validation

# --- Case-type requirements (PRD 5.1). Resource keys match the readiness table. ------------------------------
# hard: all must be true. soft: boost/tie-break. "icu_or_vent" is a derived resource.
CASE_REQUIREMENTS: dict[str, dict[str, tuple[str, ...]]] = {
    "cardiac":   {"hard": ("cath_ready", "cardiologist"), "soft": ("icu_free",)},
    "stroke":    {"hard": ("ct_ready", "neurologist"), "soft": ("icu_free",)},
    "trauma":    {"hard": ("trauma_team", "blood_ok", "ct_ready"), "soft": ("icu_free", "vent_free")},
    "obstetric": {"hard": ("obgyn", "blood_ok"), "soft": ("icu_free",)},
    "breathing": {"hard": ("icu_or_vent",), "soft": ("vent_free",)},
    "other":     {"hard": ("icu_free",), "soft": ("ct_ready",)},
}
# Static capability a resource depends on (hospital.caps key). None = no structural dependency.
RESOURCE_CAP = {
    "cath_ready": "cath", "cardiologist": "cath", "ct_ready": "ct_stroke", "neurologist": "ct_stroke",
    "trauma_team": "trauma", "obgyn": "ob_nicu", "blood_ok": "blood_bank",
    "icu_free": None, "vent_free": None, "icu_or_vent": None,
}
BED_RESOURCES = ("icu_free", "vent_free", "icu_or_vent")
# Boolean readiness flags stored per hospital (belief + ground truth)
FLAG_FIELDS = ("cath_ready", "ct_ready", "neurologist", "cardiologist", "trauma_team", "obgyn", "blood_ok")
CASE_COMPLAINT = {
    "cardiac": "chest pain", "stroke": "neurological deficit", "trauma": "injury / accident",
    "obstetric": "pregnancy / delivery", "breathing": "breathing difficulty", "other": "other critical",
}
# Crew tile ids (UI) -> engine case types are identical; API also accepts PRD aliases.
CASE_TYPE_ALIASES = {"heart": "cardiac", "accident": "trauma", "pregnancy": "obstetric", "chest_pain": "cardiac"}
