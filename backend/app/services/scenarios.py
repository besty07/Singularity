"""Deterministic, idempotent demo scenario presets (agent 3.3). Each re-run first resets the world."""
from __future__ import annotations

from typing import Any, Callable

from sqlmodel import Session, select

from .. import seed
from ..errors import not_found
from ..models import Ambulance, GroundTruth, Hospital, Readiness, utcnow
from ..ws import hub
from . import cases, geo
from .recommend import get_sim_config


def _point(pid: str) -> dict[str, Any]:
    return next(p for p in geo.load_demo_points() if p["id"] == pid)


def _place(session: Session, amb_id: str, pid: str) -> None:
    p, a = _point(pid), session.get(Ambulance, amb_id)
    if a:
        a.lat, a.lng, a.status, a.updated_at = p["lat"], p["lng"], "AVAILABLE", utcnow()
        session.add(a)


def _force(session: Session, hid: str, pin: bool = True, **fields: Any) -> None:
    """Set belief AND truth (scenario facts are real in the simulation) and pin against random flips."""
    r, t = session.get(Readiness, hid), session.get(GroundTruth, hid)
    h = session.get(Hospital, hid)
    for k, v in fields.items():
        if k in ("icu_free", "vent_free") and v is True:
            v = max(1, h.icu_total // 4) if k == "icu_free" else max(1, h.vent_total // 4)
        setattr(r, k, v)
        setattr(t, k, v)
    r.pinned = t.pinned = pin
    r.updated_at = t.updated_at = utcnow()
    session.add(r)
    session.add(t)


def _reset(session: Session, hour: float | None, monsoon: int, outage: bool = False) -> None:
    cases.close_all_active(session)
    seed.seed_readiness(session)
    for a in session.exec(select(Ambulance)).all():
        pid = dict((x[0], x[2]) for x in seed.AMBULANCES)[a.id]
        _place(session, a.id, pid)
    cfg = get_sim_config(session)
    cfg.hour_override, cfg.monsoon_level, cfg.network_outage = hour, monsoon, outage
    cfg.speed_x, cfg.strategy, cfg.live_weather, cfg.live_traffic = 1, "goldenroute", False, False
    session.add(cfg)
    session.commit()


def chest_pain_ghatkopar_peak(session: Session) -> dict[str, Any]:
    _reset(session, 9.0, 0)
    _force(session, "H10", cath_ready=False, cardiologist=False)      # Rajawadi: no cath (Tier C prior)
    _force(session, "H09", cath_ready=True, cardiologist=True, icu_free=True)   # Fortis Mulund Tier A
    session.commit()
    return {"ambulance_id": "AMB-01", "case_type": "cardiac",
            "expect": "The nearest hospital cannot treat heart attacks, so the crew is sent to a hospital that can."}


def stroke_with_diversion(session: Session) -> dict[str, Any]:
    _reset(session, 14.0, 0)
    for hid in ("H07", "H08", "H06", "H05"):                          # make stroke-ready Tier A options available
        _force(session, hid, ct_ready=True, neurologist=True, icu_free=True)
    session.commit()
    return {"ambulance_id": "AMB-02", "case_type": "stroke",
            "expect": "Start a stroke case and press GO, then close the crew's hospital from Demo control. The crew gets a switch prompt."}


def monsoon_kurla(session: Session) -> dict[str, Any]:
    _reset(session, 18.0, 3)
    session.commit()
    return {"ambulance_id": "AMB-04", "case_type": "trauma",
            "expect": "Red-alert rain closes the flood-prone roads. Routes avoid them, or are marked as risky."}


def tunnel_outage(session: Session) -> dict[str, Any]:
    _reset(session, 9.0, 0, outage=True)
    session.commit()
    return {"ambulance_id": "AMB-03", "case_type": "cardiac",
            "expect": "Signal is cut: the crew app keeps working from saved data, then catches up when you restore it."}


def impact_peak_monsoon2(session: Session) -> dict[str, Any]:
    _reset(session, 18.5, 2)
    session.commit()
    return {"run_impact": True, "expect": "100 test emergencies at 6:30 pm in heavy rain, nearest-first against GoldenRoute."}


SCENARIOS: dict[str, Callable[[Session], dict[str, Any]]] = {
    "chest_pain_ghatkopar_peak": chest_pain_ghatkopar_peak, "stroke_with_diversion": stroke_with_diversion,
    "monsoon_kurla": monsoon_kurla, "tunnel_outage": tunnel_outage, "impact_peak_monsoon2": impact_peak_monsoon2,
}


def apply(session: Session, name: str) -> dict[str, Any]:
    fn = SCENARIOS.get(name)
    if fn is None:
        raise not_found("scenario")
    info = fn(session)
    cfg = get_sim_config(session)
    hub.broadcast("sim.changed", {"scenario": name, "monsoon_level": cfg.monsoon_level, "hour_override": cfg.hour_override,
                                  "network_outage": cfg.network_outage, "speed_x": cfg.speed_x, "strategy": cfg.strategy})
    return {"scenario": name, **info}
