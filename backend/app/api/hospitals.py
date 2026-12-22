from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..db import get_session
from ..models import Ambulance
from ..schemas import ConfirmPhoneBody, ReadinessPatch
from ..services import hospital_ops
from ..services import geo

router = APIRouter(prefix="/api", tags=["hospitals"])


@router.get("/hospitals")
def hospitals(session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    return hospital_ops.list_hospitals(session)


@router.patch("/hospitals/{hospital_id}/readiness")
def patch_readiness(hospital_id: str, body: ReadinessPatch, session: Session = Depends(get_session)) -> dict[str, Any]:
    patch = body.model_dump(exclude={"actor", "no_change"})
    return hospital_ops.patch_readiness(session, hospital_id, patch, actor=body.actor or "hospital")


@router.post("/hospitals/{hospital_id}/confirm-phone")
def confirm_phone(hospital_id: str, body: ConfirmPhoneBody, session: Session = Depends(get_session)) -> dict[str, Any]:
    return hospital_ops.confirm_by_phone(session, hospital_id, body.actor or "dispatcher")


@router.get("/ambulances")
def ambulances(session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    return [{"id": a.id, "operator": a.operator, "lat": a.lat, "lng": a.lng, "status": a.status, "label": a.label}
            for a in session.exec(select(Ambulance)).all()]


@router.get("/demo-points")
def demo_points() -> list[dict[str, Any]]:
    return geo.load_demo_points()


@router.get("/flood-zones")
def flood_zones() -> list[dict[str, Any]]:
    return [{"id": z.id, "name": z.name, "lat": z.lat, "lng": z.lng, "radius_m": z.radius_m} for z in geo.load_zones()]


@router.get("/overview")
def overview(session: Session = Depends(get_session)) -> dict[str, Any]:
    """Landing page 'right now' panel: live weather (REAL), simulated clock and how many hospitals can treat what."""
    from sqlmodel import select as _select

    from ..config import CASE_REQUIREMENTS, CASE_TYPES, P_READY_THRESHOLD
    from ..models import Case
    from ..services import recommend, weather

    cfg = recommend.get_sim_config(session)
    rows = hospital_ops.list_hospitals(session)
    ready = {ct: sum(1 for h in rows if not h["diversion"] and h["p_ready"][ct] >= P_READY_THRESHOLD) for ct in CASE_TYPES}
    active = len(session.exec(_select(Case).where(Case.status.in_(("EN_ROUTE", "REDIRECTED", "RECOMMENDED")))).all())
    assert CASE_REQUIREMENTS
    return {"hour": round(recommend.effective_hour(cfg), 2), "monsoon_level": recommend.effective_rain(cfg),
            "live_weather": cfg.live_weather, "weather": weather.current(), "hospitals": len(rows),
            "ready_now": ready, "not_accepting": sum(1 for h in rows if h["diversion"]), "active_cases": active}
