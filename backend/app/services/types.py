"""Plain dataclasses shared by the pure engine modules."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional


@dataclass(frozen=True)
class HospitalState:
    id: str
    name: str
    area: str
    lat: float
    lng: float
    type: str
    tier: str                         # integration tier A/B/C
    caps: dict[str, bool]
    icu_total: int
    vent_total: int
    prior_by_hour: tuple[float, ...]
    prior_adj: float
    belief: dict[str, Any]            # icu_free, vent_free, flags, diversion
    source_tier: str                  # tier of the latest belief update
    age_min: float                    # age of the belief in minutes


@dataclass(frozen=True)
class PReady:
    p: float
    per_resource: dict[str, float]
    eff_tier: str                     # A (LIVE) / B (CONFIRMED) / C (PREDICTED)
    age_min: float
    cap_missing: tuple[str, ...] = ()  # structural capabilities the hospital lacks


@dataclass(frozen=True)
class RouteOption:
    coords: tuple[tuple[float, float], ...]   # (lat, lng)
    distance_km: float
    duration_min: float                       # free-flow minutes
    estimated: bool


@dataclass(frozen=True)
class ETAResult:
    eta_min: float
    band_min: float
    band_max: float
    distance_km: float
    route_risk: bool = False                  # all alternatives blocked by closed flood zones
    estimated: bool = False
    flood_zones: tuple[str, ...] = ()
    route_index: int = 0
    route: Optional[RouteOption] = None


@dataclass
class Candidate:
    hospital: HospitalState
    eta: ETAResult
    pready: PReady
    p_by_type: dict[str, float] = field(default_factory=dict)


@dataclass
class Ranked:
    hospital: HospitalState
    eta: ETAResult
    pready: PReady
    ett: float
    t_redirect: float
    soft_count: int
    confidence: str
    verify_by_phone: bool
    relaxation: int                   # 0 strict, 1 relaxed window/route, 2 low-P, 3 stabilise-first
    flags: list[str] = field(default_factory=list)


@dataclass
class Exclusion:
    hospital_id: str
    name: str
    reason: str                       # nocap / diversion / lowp / routeblocked / window
    detail: str
    eta_min: float


@dataclass
class MatchResult:
    ranked: list[Ranked]
    relaxation: int
    exclusions: list[Exclusion]
    nearest: Optional[Ranked]         # nearest-first comparison (ignores readiness)
