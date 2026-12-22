from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from .. import config, seed
from ..db import get_session
from ..errors import bad_request, not_found
from ..models import AuditLog, GroundTruth, Hospital, Readiness, utcnow
from ..schemas import DiversionBody, FeedBody, ImpactBody, SimConfigBody
from ..services import cases as cases_svc
from ..services import hospital_ops, impact_sim, recommend, scenarios, simulator
from ..ws import hub

router = APIRouter(prefix="/api/sim", tags=["sim"])


def config_dict(session: Session) -> dict[str, Any]:
    cfg = recommend.get_sim_config(session)
    return {"monsoon_level": cfg.monsoon_level, "live_weather": cfg.live_weather,
            "effective_monsoon": recommend.effective_rain(cfg), "live_traffic": cfg.live_traffic,
            "traffic_key": bool(config.TOMTOM_KEY), "hour_override": cfg.hour_override, "network_outage": cfg.network_outage,
            "speed_x": cfg.speed_x, "strategy": cfg.strategy, "effective_hour": round(recommend.effective_hour(cfg), 2)}


@router.get("/config")
def get_config(session: Session = Depends(get_session)) -> dict[str, Any]:
    return config_dict(session)


@router.post("/config")
def set_config(body: SimConfigBody, session: Session = Depends(get_session)) -> dict[str, Any]:
    cfg = recommend.get_sim_config(session)
    if body.monsoon_level is not None:
        cfg.monsoon_level = body.monsoon_level
    if body.clear_hour:
        cfg.hour_override = None
    elif body.hour_override is not None:
        cfg.hour_override = body.hour_override
    if body.network_outage is not None:
        cfg.network_outage = body.network_outage
    if body.speed_x is not None:
        cfg.speed_x = body.speed_x
    if body.strategy is not None:
        cfg.strategy = body.strategy
    if body.live_weather is not None:
        cfg.live_weather = body.live_weather
    if body.live_traffic is not None:
        cfg.live_traffic = body.live_traffic and bool(config.TOMTOM_KEY)
    session.add(cfg)
    cases_svc.audit(session, "admin", "admin", "CHANGE", "sim_config")
    session.commit()
    out = config_dict(session)
    hub.broadcast("sim.changed", out)
    cases_svc.reevaluate_active(session, "config")   # monsoon/hour change: ETT check applies
    return out


@router.post("/diversion")
def diversion(body: DiversionBody, session: Session = Depends(get_session)) -> dict[str, Any]:
    return hospital_ops.set_diversion(session, body.hospital_id, body.diversion)


@router.post("/feed")
def feed(body: FeedBody, session: Session = Depends(get_session)) -> dict[str, Any]:
    """Stop/resume a hospital's data feed (T3): belief stops refreshing and decays toward the prior."""
    r = session.get(Readiness, body.hospital_id)
    if r is None:
        raise not_found("hospital")
    r.feed_paused = body.paused
    session.add(r)
    session.commit()
    return {"hospital_id": body.hospital_id, "paused": r.feed_paused}


@router.post("/scenario/{name}")
def scenario(name: str, session: Session = Depends(get_session)) -> dict[str, Any]:
    out = scenarios.apply(session, name)
    if out.get("run_impact"):
        out["impact"] = _run_impact(session, ImpactBody())
    return {**out, "config": config_dict(session)}


def _live_world(session: Session) -> tuple[list[simulator.Static], dict[str, tuple[float, float]], dict[str, simulator.WorldEntry]]:
    now = utcnow()
    statics, coords, world = [], {}, {}
    for h in session.exec(select(Hospital)).all():
        r, t = session.get(Readiness, h.id), session.get(GroundTruth, h.id)
        statics.append({"id": h.id, "name": h.name, "tier": h.tier, "type": h.type, "caps": h.caps, "icu_total": h.icu_total,
                        "vent_total": h.vent_total, "prior_by_hour": h.prior_by_hour})
        coords[h.id] = (h.lat, h.lng)
        keys = ("icu_free", "vent_free", "diversion") + config.FLAG_FIELDS
        world[h.id] = simulator.WorldEntry({k: getattr(t, k) for k in keys}, {k: getattr(r, k) for k in keys},
                                           r.source_tier, max(0.0, (now - r.updated_at).total_seconds() / 60.0))
    return statics, coords, world


def _run_impact(session: Session, body: ImpactBody) -> dict[str, Any]:
    cfg = recommend.get_sim_config(session)
    seed_v = config.GLOBAL_SEED if body.seed is None else body.seed
    hour = body.hour if body.hour is not None else cfg.hour_override
    rain = body.monsoon_level if body.monsoon_level is not None else recommend.effective_rain(cfg)
    if body.source == "live":
        statics, coords, world = _live_world(session)
    else:
        statics = seed.statics_from_json()
        coords = {h["id"]: (h["lat"], h["lng"]) for h in seed.load_hospital_json()}
        world = simulator.generate_world(statics, seed_v, hour if hour is not None else 12.0)
    out = impact_sim.run_impact(statics, coords, world, body.n, seed_v, hour, rain)
    out["source"] = body.source
    return out


@router.post("/run-impact")
def run_impact(body: ImpactBody, session: Session = Depends(get_session)) -> dict[str, Any]:
    if body.n < 1:
        raise bad_request("n must be positive")
    return _run_impact(session, body)


@router.post("/purge")
def purge_now(session: Session = Depends(get_session)) -> dict[str, Any]:
    """Demo 'Purge now': purge every closed case immediately (hours=0)."""
    n = cases_svc.purge_closed(session, hours=0.0)
    return {"purged": n}


@router.get("/events")
def events() -> list[dict[str, Any]]:
    return list(hub.events)[-100:][::-1]


@router.get("/audit")
def audit_log(session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    rows = session.exec(select(AuditLog).order_by(AuditLog.id.desc())).all()  # type: ignore[attr-defined]
    return [{"ts": r.ts.isoformat() + "Z", "role": r.actor_role, "actor": r.actor_id, "action": r.action,
             "target": r.target, "detail": r.detail} for r in rows[:100]]
