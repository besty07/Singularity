from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from ..db import get_session
from ..models import PreAlert
from ..schemas import AckBody
from ..services import cases as svc

router = APIRouter(prefix="/api/prealerts", tags=["prealerts"])


@router.get("")
def list_prealerts(hospital_id: str, session: Session = Depends(get_session)) -> list[dict[str, Any]]:
    """Hospital inbox. Payload is the whitelisted pre-alert view stored at send time."""
    svc.scan_unack(session)
    rows = session.exec(select(PreAlert).where(PreAlert.hospital_id == hospital_id).order_by(PreAlert.id.desc())).all()  # type: ignore[attr-defined]
    return [{"id": p.id, "case_id": p.case_id, "status": p.status, "decline_reason": p.decline_reason,
             "payload": p.payload, "sent_at": p.sent_at.isoformat() + "Z",
             "ack_deadline": p.ack_deadline.isoformat() + "Z" if p.ack_deadline else None} for p in rows[:50]]


@router.post("/{prealert_id}/ack")
def ack(prealert_id: int, body: AckBody, session: Session = Depends(get_session)) -> dict[str, Any]:
    return svc.ack_prealert(session, prealert_id, body.status, body.reason, body.event_id)
