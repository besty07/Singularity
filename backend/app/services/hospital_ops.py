"""Hospital-facing operations: readiness listing/patching (Tier-B taps), diversion, phone confirmation."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlmodel import Session

from .. import config
from ..errors import not_found
from ..models import GroundTruth, Hospital, Readiness, utcnow
from ..ws import hub
from . import cases, readiness, recommend
from .recommend import TIER_LABEL, get_sim_config


def list_hospitals(session: Session, now: Optional[datetime] = None) -> list[dict[str, Any]]:
    now = now or utcnow()
    cfg = get_sim_config(session)
    hour = recommend.effective_hour(cfg)
    out = []
    for s in recommend.load_states(session, now):
        eff = readiness.effective_tier(s.source_tier, s.age_min)
        p_by = {ct: round(readiness.p_ready(s, config.CASE_REQUIREMENTS[ct]["hard"], hour).p, 3) for ct in config.CASE_TYPES}
        out.append({
            "id": s.id, "name": s.name, "area": s.area, "lat": s.lat, "lng": s.lng, "type": s.type,
            "integration_tier": s.tier, "tier": eff, "tier_label": TIER_LABEL[eff], "source_tier": s.source_tier,
            "age_min": round(s.age_min, 1), "icu_total": s.icu_total, "vent_total": s.vent_total,
            "caps": s.caps, "readiness": s.belief, "diversion": bool(s.belief.get("diversion")),
            "p_ready": p_by, "call_to_confirm": eff == "C", "data_status": "SIMULATED",
        })
    return out


def _apply(row: Any, patch: dict[str, Any]) -> None:
    for k, v in patch.items():
        setattr(row, k, v)


def patch_readiness(session: Session, hospital_id: str, patch: dict[str, Any], actor: str = "hospital",
                    now: Optional[datetime] = None, source_tier: str = "B") -> dict[str, Any]:
    """Tier-B staff update: staff report reality, so belief AND hidden truth change; belief is stamped fresh."""
    now = now or utcnow()
    h = session.get(Hospital, hospital_id)
    r = session.get(Readiness, hospital_id)
    t = session.get(GroundTruth, hospital_id)
    if h is None or r is None or t is None:
        raise not_found("hospital")
    fields: dict[str, Any] = {}
    for k in ("icu_free", "vent_free", "diversion") + config.FLAG_FIELDS:
        if patch.get(k) is not None:
            fields[k] = patch[k]
    for k, v in (patch.get("specialists") or {}).items():
        if k in config.FLAG_FIELDS:
            fields[k] = bool(v)
    if "icu_free" in fields:
        fields["icu_free"] = max(0, min(h.icu_total, int(fields["icu_free"])))
    if "vent_free" in fields:
        fields["vent_free"] = max(0, min(h.vent_total, int(fields["vent_free"])))
    for k in config.FLAG_FIELDS:       # cannot enable what the hospital structurally lacks
        if fields.get(k) and not h.caps.get(config.RESOURCE_CAP[k], False):
            fields[k] = False
    _apply(r, fields)
    _apply(t, fields)
    r.source_tier = source_tier
    r.updated_at = now
    t.updated_at = now
    session.add(r)
    session.add(t)
    cases.audit(session, "hospital", actor, "CHANGE", f"hospital:{hospital_id}", ",".join(sorted(fields)) or "no_change")
    session.commit()
    hub.publish([f"hospital:{hospital_id}", "dispatch"], "readiness.updated",
                {"hospital_id": hospital_id, "name": h.name, "changed": sorted(fields)})
    cases.reevaluate_active(session, "readiness")
    return next(x for x in list_hospitals(session, now) if x["id"] == hospital_id)


def confirm_by_phone(session: Session, hospital_id: str, actor: str = "dispatcher") -> dict[str, Any]:
    """Dispatcher 'Confirmed by phone': refreshes belief with a Tier-B-like stamp from current truth."""
    t = session.get(GroundTruth, hospital_id)
    if t is None:
        raise not_found("hospital")
    return patch_readiness(session, hospital_id, {k: getattr(t, k) for k in
                           ("icu_free", "vent_free") + config.FLAG_FIELDS}, actor=actor)


def set_diversion(session: Session, hospital_id: str, diversion: bool, actor: str = "admin") -> dict[str, Any]:
    return patch_readiness(session, hospital_id, {"diversion": diversion}, actor=actor)
