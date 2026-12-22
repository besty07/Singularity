"""Mumbai-aware ETA (PRD 7). Interface: get_eta(origin, dest, context) -> ETAResult."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Sequence

from .. import config
from . import geo, routing
from .types import ETAResult, RouteOption

LatLng = tuple[float, float]


@dataclass(frozen=True)
class EtaContext:
    hour: float            # effective IST hour, decimal
    rain_level: int = 0    # 0..3
    allow_network: bool = False
    live_cong: Optional[float] = None   # live citywide congestion factor (TomTom); overrides the hour table


def congestion_mult(hour: float, live: Optional[float] = None) -> float:
    """Time-of-day multiplier   # PRD 7 table (data/congestion.json). A live traffic factor replaces it when given."""
    if live is not None:
        return live
    h = hour % 24
    for lo, hi, mult in geo.load_congestion()["table"]:
        if lo <= h < hi:
            return float(mult)
    return 1.0


def is_peak(hour: float, live: Optional[float] = None) -> bool:
    return congestion_mult(hour, live) >= config.PEAK_CONGESTION_MIN


def rain_factor(level: int) -> float:
    return config.RAIN_FACTORS[max(0, min(3, level))]


def band_pct(hour: float, live: Optional[float] = None) -> float:
    return config.BAND_PEAK if is_peak(hour, live) else config.BAND_OFFPEAK


def route_eta_minutes(route: RouteOption, hits: Sequence[str], corr_frac: float, hour: float, rain_level: int,
                      live: Optional[float] = None) -> float:
    """ETA = free_flow x congestion(hour, corridor) x rain x ambulance_priority + flood_penalty  # PRD 7.
    Per-segment sums collapse to this form because the corridor boost is applied to the in-corridor
    length fraction of an otherwise uniform-speed route."""
    cong = congestion_mult(hour, live)
    if is_peak(hour, live):
        cong *= 1.0 + config.CORRIDOR_BOOST * corr_frac
    eta = route.duration_min * cong * rain_factor(rain_level) * config.AMBULANCE_PRIORITY
    if rain_level == 2:
        eta += config.FLOOD_PENALTY_MIN * len(hits)
    return eta


def eta_from_routes(routes: Sequence[RouteOption], ctx: EtaContext) -> ETAResult:
    """Score every alternative; at level 3 routes touching a flood zone are rejected."""
    scored = []
    for i, r in enumerate(routes):
        hits = geo.zones_hit(r.coords) if ctx.rain_level >= 2 else ()
        eta = route_eta_minutes(r, hits, geo.corridor_fraction(r.coords), ctx.hour, ctx.rain_level, ctx.live_cong)
        blocked = ctx.rain_level >= config.RAIN_CLOSED_LEVEL and bool(hits)
        scored.append((blocked, eta, i, r, hits))
    open_routes = [s for s in scored if not s[0]]
    risk = not open_routes
    blocked, eta, idx, route, hits = min(open_routes or scored, key=lambda s: s[1])
    pct = band_pct(ctx.hour, ctx.live_cong)
    return ETAResult(eta_min=eta, band_min=eta * (1 - pct), band_max=eta * (1 + pct), distance_km=route.distance_km,
                     route_risk=risk, estimated=route.estimated, flood_zones=tuple(hits), route_index=idx, route=route)


def get_eta(origin: LatLng, dest: LatLng, ctx: EtaContext) -> ETAResult:
    return eta_from_routes(routing.get_routes(origin, dest, ctx.allow_network), ctx)


def fast_eta_min(a: LatLng, b: LatLng, hour: float, rain_level: int, live: Optional[float] = None) -> float:
    """Heuristic ETA (haversine x 1.4 at 28 km/h, then the same multipliers). Used for hospital-to-hospital
    redirect cost and the impact simulator (no routing calls)."""
    free = geo.haversine_km(a, b) * config.ROAD_FACTOR / config.BASE_SPEED_KMH * 60.0
    return free * congestion_mult(hour, live) * rain_factor(rain_level) * config.AMBULANCE_PRIORITY


def fast_eta_result(a: LatLng, b: LatLng, hour: float, rain_level: int) -> ETAResult:
    eta = fast_eta_min(a, b, hour, rain_level)
    pct = band_pct(hour)
    return ETAResult(eta, eta * (1 - pct), eta * (1 + pct), geo.haversine_km(a, b) * config.ROAD_FACTOR, estimated=True)
