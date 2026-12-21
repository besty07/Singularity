from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlmodel import Session, select

from .. import config
from ..db import get_session
from ..errors import not_found
from ..models import Case
from ..services import cases as svc

router = APIRouter(prefix="/api", tags=["track"])


@router.get("/track/{token}")
def track(token: str, session: Session = Depends(get_session)) -> dict[str, Any]:
    """Family view: exactly {hospital_name, eta_min, status} (T7)."""
    return svc.family_view(session, token)


@router.get("/demo/family-link")
def demo_family_link(session: Session = Depends(get_session)) -> dict[str, Any]:
    """Demo convenience only (config.DEMO_MODE): token of the latest confirmed case."""
    if not config.DEMO_MODE:
        raise not_found("demo link")
    c = session.exec(select(Case).where(Case.track_token != None).order_by(Case.id.desc())).first()  # noqa: E711
    if c is None:
        return {"url": None}
    return {"url": f"/track/{c.track_token}"}
