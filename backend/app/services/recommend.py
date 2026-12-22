"""Glue between DB state and the pure matching engine (N10 Matching Engine + N11 ETA + N12 readiness read)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable, Iterable, Optional

from sqlmodel import Session, select

from .. import config
from ..models import Hospital, Readiness, SimConfig, utcnow
from . import eta as etam
from . import explain, geo, matching, readiness
from .types import Candidate, HospitalState, MatchResult, Ranked

LatLng = tuple[float, float]
TIER_LABEL = {"A": "Live", "B": "Staff-confirmed", "C": "Estimated"}
PLAIN_LABELS = {  # crew-facing names for readiness resources
    "cath_ready": "Heart-attack lab", "cardiologist": "Heart specialist", "ct_ready": "CT scanner",
    "neurologist": "Brain specialist", "trauma_team": "Trauma team", "blood_ok": "Blood available",
    "obgyn": "Maternity doctor", "icu_or_vent": "ICU or ventilator", "icu_free": "ICU bed", "vent_free": "Ventilator",
}
BELIEF_KEYS = ("icu_free", "vent_free", "diversion") + config.FLAG_FIELDS


def get_sim_config(session: Session) -> SimConfig:
    cfg = session.get(SimConfig, 1)
    if cfg is None:
        cfg = SimConfig(id=1)
        session.add(cfg)
        session.commit()
    return cfg


def effective_hour(cfg: SimConfig, now_utc: Optional[datetime] = None) -> float:
    """hour_override if set, else Asia/Kolkata wall clock   # agent 3.5"""
    if cfg.hour_override is not None:
        return float(cfg.hour_override)
    from datetime import timezone
    n = (now_utc or datetime.now(timezone.utc)).astimezone(config.IST)
    return n.hour + n.minute / 60.0


def effective_rain(cfg: SimConfig) -> int:
    """Monsoon level: the admin setting, or real Mumbai weather when 'live weather' is switched on."""
    if cfg.live_weather:
        from . import weather
        w = weather.current()
        if w.get("available"):
            return int(w["suggested_level"])
    return cfg.monsoon_level


def effective_traffic(cfg: SimConfig) -> Optional[float]:
    """Live citywide congestion factor when 'live traffic' is on and a TomTom key works; otherwise None (table model)."""
    if cfg.live_traffic:
        from . import traffic
        t = traffic.current()
        if t.get("available"):
            return float(t["factor"])
    return None


def to_state(h: Hospital, r: Readiness, now: datetime) -> HospitalState:
    return HospitalState(
        id=h.id, name=h.name, area=h.area, lat=h.lat, lng=h.lng, type=h.type, tier=h.tier, caps=dict(h.caps),
        icu_total=h.icu_total, vent_total=h.vent_total, prior_by_hour=tuple(h.prior_by_hour), prior_adj=h.prior_adj,
        belief={k: getattr(r, k) for k in BELIEF_KEYS}, source_tier=r.source_tier,
        age_min=max(0.0, (now - r.updated_at).total_seconds() / 60.0))


def load_states(session: Session, now: Optional[datetime] = None) -> list[HospitalState]:
    now = now or utcnow()
    rows = session.exec(select(Hospital, Readiness).where(Hospital.id == Readiness.hospital_id)).all()
    return [to_state(h, r, now) for h, r in rows]


def inter_eta_fn(states: Iterable[HospitalState], hour: float, rain: int, live: Optional[float] = None) -> Callable[[str, str], float]:
    pos = {s.id: (s.lat, s.lng) for s in states}
    memo: dict[tuple[str, str], float] = {}

    def f(a: str, b: str) -> float:
        k = (a, b)
        if k not in memo:
            memo[k] = etam.fast_eta_min(pos[a], pos[b], hour, rain, live)
        return memo[k]
    return f


def build_candidates(states: list[HospitalState], origin: LatLng, case_type: str, hour: float, rain: int,
                     allow_network: bool = False, exclude: Iterable[str] = (), live: Optional[float] = None) -> list[Candidate]:
    ctx = etam.EtaContext(hour=hour, rain_level=rain, allow_network=allow_network, live_cong=live)
    reqs = config.CASE_REQUIREMENTS[case_type]["hard"]
    skip = set(exclude)
    out = []
    for s in states:
        if s.id in skip:
            continue
        out.append(Candidate(s, etam.get_eta(origin, (s.lat, s.lng), ctx), readiness.p_ready(s, reqs, hour)))
    return out


def _chips(r: Ranked, case_type: str) -> list[dict[str, str]]:
    reqs = list(config.CASE_REQUIREMENTS[case_type]["hard"])
    soft = list(config.CASE_REQUIREMENTS[case_type]["soft"])
    keys = (reqs + soft)[:3]
    chips = []
    for k in keys:
        label = PLAIN_LABELS.get(k, k)
        if not readiness.structural_ok(k, r.hospital.caps):
            state = "missing"
        elif r.pready.eff_tier in ("A", "B") and readiness.resource_available(k, r.hospital.belief):
            state = "ready"
        else:
            state = "predicted"
        chips.append({"label": label, "state": state})
    return chips


def rec_to_dict(r: Ranked, match: MatchResult, case_type: str, idx: int) -> dict[str, Any]:
    reason = explain.explain(match, case_type) if idx == 0 else explain.short_reason(r, match.ranked[0], case_type)
    route = r.eta.route
    coords = geo.simplify(route.coords) if route else []
    return {
        "hospital": {"id": r.hospital.id, "name": r.hospital.name, "area": r.hospital.area, "lat": r.hospital.lat,
                     "lng": r.hospital.lng, "type": r.hospital.type},
        "eta_min": round(r.eta.eta_min, 1), "eta_band": [round(r.eta.band_min, 1), round(r.eta.band_max, 1)],
        "distance_km": round(r.eta.distance_km, 1), "ett": round(r.ett, 1), "p_ready": round(r.pready.p, 3),
        "tier": r.pready.eff_tier, "tier_label": TIER_LABEL[r.pready.eff_tier],
        "data_age_min": round(r.pready.age_min, 1), "confidence": r.confidence,
        "verify_by_phone": r.verify_by_phone, "chips": _chips(r, case_type), "flags": list(r.flags),
        "reason": reason, "relaxation": r.relaxation,
        "route": {"coords": [[round(a, 5), round(b, 5)] for a, b in coords], "estimated": r.eta.estimated,
                  "flood_zones": list(r.eta.flood_zones)},
    }


@dataclass
class Recommendation:
    match: MatchResult
    recs: list[dict[str, Any]]
    hour: float
    rain: int


def recommend(session: Session, origin: LatLng, case_type: str, exclude: Iterable[str] = (),
              allow_network: bool = False, strategy: Optional[str] = None) -> Recommendation:
    cfg = get_sim_config(session)
    hour, rain, live = effective_hour(cfg), effective_rain(cfg), effective_traffic(cfg)
    states = load_states(session)
    cands = build_candidates(states, origin, case_type, hour, rain, allow_network, exclude, live)
    inter = inter_eta_fn(states, hour, rain, live)
    strat = strategy or cfg.strategy
    match = matching.nearest_first(cands, case_type, inter) if strat == "nearest" else matching.rank(cands, case_type, inter)
    recs = [rec_to_dict(r, match, case_type, i) for i, r in enumerate(match.ranked)]
    if strat == "nearest" and recs:
        recs[0]["reason"] = "Nearest-first mode: closest emergency department, readiness not considered."
    return Recommendation(match, recs, hour, rain)
