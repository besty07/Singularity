from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlmodel import Session, select

from .. import config
from ..db import get_session
from ..errors import bad_request
from ..models import Case
from ..schemas import CaseCreate, ConfirmBody, EventBody, LocationBody, OverrideBody, VitalsBody
from ..services import cases as svc
from ..services import privacy

router = APIRouter(prefix="/api/cases", tags=["cases"])


@router.post("")
def create_case(body: CaseCreate, session: Session = Depends(get_session)) -> dict[str, Any]:
    try:
        body.check()
    except ValueError as e:
        raise bad_request(str(e), "invalid_coordinates")
    case, recs = svc.create_case(session, body.ambulance_id, body.case_type, body.lat, body.lng, body.severity,
                                 body.age_band, body.sex)
    return {"case": svc.case_state(session, case), "recommendations": recs}


@router.get("")
def list_cases(active: bool = Query(True), session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    """Dispatcher queue: whitelisted fields only (privacy.DISPATCH_CASE_FIELDS)."""
    svc.scan_unack(session)
    q = select(Case).order_by(Case.id.desc())  # type: ignore[attr-defined]
    rows = session.exec(q).all()
    if active:
        rows = [c for c in rows if c.status in config.ACTIVE_CASE_STATUSES]
    out = []
    for c in rows[:100]:
        v = privacy.build_dispatch_case_view(c)
        pa = svc.primary_alert(session, c.id, c.chosen_hospital_id)  # type: ignore[arg-type]
        v["alert_status"] = pa.status if pa else None
        v["alert_id"] = pa.id if pa else None
        out.append(v)
    return out


@router.get("/{case_id}")
def get_case(case_id: int, session: Session = Depends(get_session)) -> dict[str, Any]:
    svc.scan_unack(session)
    return svc.case_state(session, svc.get_case(session, case_id))


@router.post("/{case_id}/confirm")
def confirm(case_id: int, body: ConfirmBody, session: Session = Depends(get_session)) -> dict[str, Any]:
    return svc.confirm_case(session, case_id, body.hospital_id, body.event_id)


@router.post("/{case_id}/location")
def location(case_id: int, body: LocationBody, session: Session = Depends(get_session)) -> dict[str, Any]:
    return svc.update_location(session, case_id, body.lat, body.lng, body.event_id)


@router.post("/{case_id}/vitals")
def vitals(case_id: int, body: VitalsBody, session: Session = Depends(get_session)) -> dict[str, Any]:
    return svc.add_vitals(session, case_id, body.model_dump(exclude={"event_id"}), body.event_id)


@router.post("/{case_id}/switch")
def switch(case_id: int, body: EventBody, session: Session = Depends(get_session)) -> dict[str, Any]:
    return svc.switch_case(session, case_id, body.event_id)


@router.post("/{case_id}/arrived")
def arrived(case_id: int, body: EventBody, session: Session = Depends(get_session)) -> dict[str, Any]:
    return svc.arrived(session, case_id, body.event_id)


@router.post("/{case_id}/override")
def override(case_id: int, body: OverrideBody, session: Session = Depends(get_session)) -> dict[str, Any]:
    return svc.override_case(session, case_id, body.hospital_id, body.reason, event_id=body.event_id)
