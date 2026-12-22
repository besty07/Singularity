"""N9 Case Service + N13 Pre-Alert + N14 Redirect Orchestrator (prototype, one process).
Case lifecycle: CREATED -> RECOMMENDED -> EN_ROUTE -> REDIRECTED -> ARRIVED -> CLOSED (purged).
All state-changing commands accept a client event_id and are idempotent."""
from __future__ import annotations

import logging
import secrets
from datetime import datetime, timedelta
from typing import Any, Optional

from sqlmodel import Session, select

from .. import config
from ..errors import ApiError, bad_request, conflict, not_found
from ..models import (Ambulance, AuditLog, Case, CaseEvent, GroundTruth, Hospital, PreAlert, utcnow)
from ..ws import hub
from . import eta as etam
from . import geo, privacy, readiness, recommend, redirect, simulator
from .recommend import get_sim_config

log = logging.getLogger("goldenroute")  # logs carry case_code + event type only (no request bodies)
LatLng = tuple[float, float]


# --- helpers ------------------------------------------------------------------------------------------
def audit(session: Session, role: str, actor: str, action: str, target: str, detail: Optional[str] = None) -> None:
    session.add(AuditLog(actor_role=role, actor_id=actor, action=action, target=target, detail=detail))


def get_case(session: Session, case_id: int) -> Case:
    case = session.get(Case, case_id)
    if case is None:
        raise not_found("case")
    return case


def claim_event(session: Session, event_id: Optional[str], case_id: int, type_: str, payload: dict[str, Any]) -> bool:
    """Idempotency: False if this client event was already processed."""
    if not event_id:
        return True
    if session.get(CaseEvent, event_id) is not None:
        return False
    session.add(CaseEvent(id=event_id, case_id=case_id, type=type_, payload=payload))
    session.flush()
    return True


def _new_code(session: Session) -> str:
    for _ in range(50):
        code = config.CASE_CODE_PREFIX + "".join(secrets.choice(config.CASE_CODE_ALPHABET) for _ in range(3))
        if session.exec(select(Case).where(Case.code == code)).first() is None:
            return code
    raise ApiError(500, "code_exhausted", "could not allocate a case code")


def hospital_brief(h: Hospital) -> dict[str, Any]:
    return {"id": h.id, "name": h.name, "area": h.area, "lat": h.lat, "lng": h.lng}


def _hospital(session: Session, hid: Optional[str]) -> Hospital:
    h = session.get(Hospital, hid) if hid else None
    if h is None:
        raise not_found("hospital")
    return h


def _cfg_ctx(session: Session) -> etam.EtaContext:
    cfg = get_sim_config(session)
    return etam.EtaContext(hour=recommend.effective_hour(cfg), rain_level=recommend.effective_rain(cfg),
                           live_cong=recommend.effective_traffic(cfg))


def primary_alert(session: Session, case_id: int, hospital_id: Optional[str]) -> Optional[PreAlert]:
    if not hospital_id:
        return None
    return session.exec(select(PreAlert).where(
        PreAlert.case_id == case_id, PreAlert.hospital_id == hospital_id,
        PreAlert.status.in_(("SENT", "ACCEPTED", "DECLINED", "UNACK")))).first()  # type: ignore[attr-defined]


def case_state(session: Session, case: Case) -> dict[str, Any]:
    """Crew-facing state of a case (no PII exists; family token only as a relative URL)."""
    h = session.get(Hospital, case.chosen_hospital_id) if case.chosen_hospital_id else None
    st = session.get(Hospital, case.standby_hospital_id) if case.standby_hospital_id else None
    pa = primary_alert(session, case.id, case.chosen_hospital_id) if case.id else None
    cfg = get_sim_config(session)
    return {
        "id": case.id, "code": case.code, "case_type": case.case_type, "status": case.status,
        "chosen_hospital": hospital_brief(h) if h else None, "standby_hospital": hospital_brief(st) if st else None,
        "eta_min": None if case.eta_min is None else round(case.eta_min, 1),
        "eta_band": None if case.eta_band_min is None else [round(case.eta_band_min, 1), round(case.eta_band_max or 0, 1)],
        "alert_status": pa.status if pa else None, "decline_reason": pa.decline_reason if pa else None,
        "redirect_suggestion": case.redirect_suggestion,
        "track_url": f"/track/{case.track_token}" if case.track_token else None,
        "cur": [case.cur_lat, case.cur_lng], "origin": [case.origin_lat, case.origin_lng],
        "vitals": case.vitals, "strategy": case.strategy,
        "sim": {"speed_x": cfg.speed_x, "network_outage": cfg.network_outage},
    }


# --- create -----------------------------------------------------------------------------------------------
def create_case(session: Session, ambulance_id: str, case_type: str, lat: Optional[float], lng: Optional[float],
                severity: str = "critical", age_band: Optional[str] = None, sex: Optional[str] = None
                ) -> tuple[Case, list[dict[str, Any]]]:
    amb = session.get(Ambulance, ambulance_id)
    if amb is None:
        raise not_found("ambulance")
    origin: LatLng = (lat, lng) if lat is not None and lng is not None else (amb.lat, amb.lng)  # type: ignore[assignment]
    cfg = get_sim_config(session)
    rec = recommend.recommend(session, origin, case_type, allow_network=False)
    case = Case(code=_new_code(session), ambulance_id=amb.id, case_type=case_type, severity=severity,
                triage_level="Red" if severity == "critical" else "Orange", origin_lat=origin[0], origin_lng=origin[1],
                cur_lat=origin[0], cur_lng=origin[1], age_band=age_band, sex=sex,
                complaint=config.CASE_COMPLAINT[case_type], status="RECOMMENDED", recommendations=rec.recs,
                strategy=cfg.strategy)
    if rec.recs:
        case.eta_min = rec.recs[0]["eta_min"]
    amb.status = "ON_CALL"
    amb.lat, amb.lng, amb.updated_at = origin[0], origin[1], utcnow()
    session.add(case)
    session.add(amb)
    audit(session, "crew", amb.id, "CHANGE", f"case:{case.code}", "created")
    session.commit()
    session.refresh(case)
    log.info("case=%s event=case.created", case.code)
    hub.publish(["dispatch"], "case.created", {"case_id": case.id, "case_code": case.code, "status": case.status})
    return case, rec.recs


# --- confirm / pre-alert -------------------------------------------------------------------------------------
def _create_prealert(session: Session, case: Case, hospital_id: str, standby: bool, now: datetime) -> PreAlert:
    amb = session.get(Ambulance, case.ambulance_id)
    payload = privacy.build_hospital_view(case, amb.label if amb else "", standby=standby)
    pa = PreAlert(case_id=case.id, hospital_id=hospital_id, payload=payload, sent_at=now,   # type: ignore[arg-type]
                  status="STANDBY" if standby else "SENT",
                  ack_deadline=None if standby else now + timedelta(seconds=config.ACK_TIMEOUT_S))
    session.add(pa)
    session.flush()
    hub.publish([f"hospital:{hospital_id}", "dispatch"], "prealert.created",
                {"prealert_id": pa.id, "hospital_id": hospital_id, "status": pa.status, "case_code": case.code,
                 "payload": payload, "ack_deadline": pa.ack_deadline.isoformat() + "Z" if pa.ack_deadline else None})
    return pa


def _find_rec(case: Case, hospital_id: str) -> Optional[dict[str, Any]]:
    return next((r for r in case.recommendations if r["hospital"]["id"] == hospital_id), None)


def confirm_case(session: Session, case_id: int, hospital_id: str, event_id: Optional[str] = None,
                 now: Optional[datetime] = None) -> dict[str, Any]:
    now = now or utcnow()
    case = get_case(session, case_id)
    if case.status in ("ARRIVED", "CLOSED"):
        raise conflict("case is already closed")
    hosp = _hospital(session, hospital_id)
    if case.status in ("EN_ROUTE", "REDIRECTED") and case.chosen_hospital_id == hospital_id:
        return {**case_state(session, case), "duplicate": True}
    if not claim_event(session, event_id, case.id, "confirm", {"hospital_id": hospital_id}):  # type: ignore[arg-type]
        return {**case_state(session, case), "duplicate": True}
    rec = _find_rec(case, hospital_id)
    if rec is None:
        e = etam.get_eta((case.cur_lat, case.cur_lng), (hosp.lat, hosp.lng), _cfg_ctx(session))
        case.eta_min, case.eta_band_min, case.eta_band_max = e.eta_min, e.band_min, e.band_max
    else:
        case.eta_min = rec["eta_min"]
        case.eta_band_min, case.eta_band_max = rec["eta_band"]
    case.chosen_was_top = bool(case.recommendations) and case.recommendations[0]["hospital"]["id"] == hospital_id
    case.chosen_hospital_id = hospital_id
    case.status = "EN_ROUTE"
    case.confirmed_at = now
    case.last_alert_update_at = now
    case.track_token = secrets.token_urlsafe(9)
    runner = next((r["hospital"]["id"] for r in case.recommendations if r["hospital"]["id"] != hospital_id), None)
    case.standby_hospital_id = runner
    session.add(case)
    _create_prealert(session, case, hospital_id, standby=False, now=now)
    if runner:
        _create_prealert(session, case, runner, standby=True, now=now)   # soft-hold (PRD 8.2.3)
    amb = session.get(Ambulance, case.ambulance_id)
    if amb:
        amb.status = "EN_ROUTE"
        session.add(amb)
    audit(session, "crew", case.ambulance_id, "CHANGE", f"case:{case.code}", "confirm")
    session.commit()
    session.refresh(case)
    log.info("case=%s event=case.confirmed", case.code)
    hub.publish([f"case:{case.id}", "dispatch"], "recommendation.updated",
                {"case_id": case.id, "case_code": case.code, "status": case.status, "hospital_id": hospital_id})
    return case_state(session, case)


# --- re-rank + redirect orchestration ----------------------------------------------------------------------------
def evaluate_redirect(session: Session, case: Case, trigger: str, now: Optional[datetime] = None) -> Optional[dict[str, Any]]:
    """Re-rank from the ambulance's current position; store/publish a SWITCH suggestion if warranted.
    Never changes the destination itself (PRD 8.2.4)."""
    if case.status not in ("EN_ROUTE", "REDIRECTED") or not case.chosen_hospital_id:
        return None
    declined = set(case.declined_hospital_ids or [])
    rec = recommend.recommend(session, (case.cur_lat, case.cur_lng), case.case_type, exclude=declined)
    dec = redirect.evaluate(case.chosen_hospital_id, case.eta_min, rec.match, declined,
                            check_ett=case.chosen_was_top and trigger == "config")
    existing = case.redirect_suggestion
    if not dec.suggest or dec.target is None:
        if existing and existing.get("trigger") in ("eta", "not_ready") and trigger != "declined":
            case.redirect_suggestion = None
            session.add(case)
            session.commit()
            hub.publish([f"case:{case.id}", "dispatch"], "redirect.suggested", {"case_id": case.id, "suggestion": None})
        return None
    target = dec.target
    cur_h = session.get(Hospital, case.chosen_hospital_id)
    new = {
        "trigger": dec.trigger, "target": hospital_brief(_hospital(session, target.hospital.id)),
        "eta_min": round(target.eta.eta_min, 1), "delta_eta_min": round(dec.delta_eta_min, 1),
        "banner": redirect.banner_text(cur_h.name if cur_h else "Hospital", target.hospital.name, dec.delta_eta_min, dec.trigger),
        "rec": rec.recs[0], "alternates": rec.recs[1:], "created_at": (now or utcnow()).isoformat() + "Z",
    }
    same = existing and existing.get("target", {}).get("id") == new["target"]["id"] and existing.get("trigger") == new["trigger"]
    if same:
        new["created_at"] = existing["created_at"]
        case.redirect_suggestion = new
        session.add(case)
        session.commit()
        return new
    case.redirect_suggestion = new
    session.add(case)
    audit(session, "system", "redirect", "CHANGE", f"case:{case.code}", f"suggest:{dec.trigger}")
    session.commit()
    log.info("case=%s event=redirect.suggested", case.code)
    hub.publish([f"case:{case.id}", "dispatch"], "redirect.suggested",
                {"case_id": case.id, "case_code": case.code, "trigger": dec.trigger, "suggestion": new})
    return new


def reevaluate_active(session: Session, trigger: str = "readiness") -> int:
    cases = session.exec(select(Case).where(Case.status.in_(("EN_ROUTE", "REDIRECTED")))).all()  # type: ignore[attr-defined]
    n = 0
    for c in cases:
        if evaluate_redirect(session, c, trigger):
            n += 1
    return n


def _apply_switch(session: Session, case: Case, target_id: str, now: datetime, alternates: list[dict[str, Any]],
                  new_rec: Optional[dict[str, Any]]) -> None:
    old = case.chosen_hospital_id
    for pa in session.exec(select(PreAlert).where(PreAlert.case_id == case.id,
                                                   PreAlert.status.in_(("SENT", "UNACK", "ACCEPTED", "STANDBY")))).all():  # type: ignore[attr-defined]
        if pa.hospital_id == target_id and pa.status == "STANDBY":
            continue
        if pa.hospital_id == old or pa.status == "STANDBY":
            pa.status = "CANCELLED"
            session.add(pa)
            hub.publish([f"hospital:{pa.hospital_id}", "dispatch"], "prealert.ack",
                        {"prealert_id": pa.id, "hospital_id": pa.hospital_id, "status": "CANCELLED", "case_code": case.code})
    hosp = _hospital(session, target_id)
    if new_rec:
        case.eta_min = new_rec["eta_min"]
        case.eta_band_min, case.eta_band_max = new_rec["eta_band"]
    else:
        e = etam.get_eta((case.cur_lat, case.cur_lng), (hosp.lat, hosp.lng), _cfg_ctx(session))
        case.eta_min, case.eta_band_min, case.eta_band_max = e.eta_min, e.band_min, e.band_max
    case.chosen_hospital_id = target_id
    case.status = "REDIRECTED"
    case.redirect_suggestion = None
    case.chosen_was_top = True
    case.t5_sent = False
    case.last_alert_update_at = now
    case.recommendations = ([new_rec] if new_rec else []) + alternates
    runner = next((r["hospital"]["id"] for r in alternates if r["hospital"]["id"] != target_id), None)
    case.standby_hospital_id = runner
    session.add(case)
    session.flush()
    promoted = session.exec(select(PreAlert).where(PreAlert.case_id == case.id, PreAlert.hospital_id == target_id,
                                                    PreAlert.status == "STANDBY")).first()
    if promoted:
        promoted.status = "SENT"
        promoted.payload = privacy.build_hospital_view(case, _label(session, case))
        promoted.ack_deadline = now + timedelta(seconds=config.ACK_TIMEOUT_S)
        promoted.sent_at = now
        session.add(promoted)
        hub.publish([f"hospital:{target_id}", "dispatch"], "prealert.created",
                    {"prealert_id": promoted.id, "hospital_id": target_id, "status": "SENT", "case_code": case.code,
                     "payload": promoted.payload, "ack_deadline": promoted.ack_deadline.isoformat() + "Z"})
    else:
        _create_prealert(session, case, target_id, standby=False, now=now)
    if runner:
        _create_prealert(session, case, runner, standby=True, now=now)


def _label(session: Session, case: Case) -> str:
    amb = session.get(Ambulance, case.ambulance_id)
    return amb.label if amb else ""


def switch_case(session: Session, case_id: int, event_id: Optional[str] = None, now: Optional[datetime] = None) -> dict[str, Any]:
    now = now or utcnow()
    case = get_case(session, case_id)
    sug = case.redirect_suggestion
    if not claim_event(session, event_id, case.id, "switch", {}):  # type: ignore[arg-type]
        return {**case_state(session, case), "duplicate": True}
    if not sug:
        raise conflict("there is no redirect suggestion to switch to", "no_suggestion")
    _apply_switch(session, case, sug["target"]["id"], now, sug.get("alternates", []), sug.get("rec"))
    audit(session, "crew", case.ambulance_id, "CHANGE", f"case:{case.code}", "switch")
    session.commit()
    session.refresh(case)
    log.info("case=%s event=case.switched", case.code)
    hub.publish([f"case:{case.id}", "dispatch"], "recommendation.updated",
                {"case_id": case.id, "case_code": case.code, "status": case.status, "hospital_id": case.chosen_hospital_id})
    state = case_state(session, case)
    state["route"] = (sug.get("rec") or {}).get("route")
    return state


def override_case(session: Session, case_id: int, hospital_id: str, reason: str, actor: str = "dispatcher",
                  event_id: Optional[str] = None, now: Optional[datetime] = None) -> dict[str, Any]:
    """Dispatcher override: reason is mandatory and audited (PRD 9.2 / 9.4 D1)."""
    now = now or utcnow()
    if not reason or not reason.strip():
        raise bad_request("an override reason is required", "reason_required")
    case = get_case(session, case_id)
    if case.status in ("ARRIVED", "CLOSED"):
        raise conflict("case is already closed")
    _hospital(session, hospital_id)
    if not claim_event(session, event_id, case.id, "override", {"hospital_id": hospital_id}):  # type: ignore[arg-type]
        return {**case_state(session, case), "duplicate": True}
    case.override_reason = reason[:60]
    session.add(case)
    if case.status in ("EN_ROUTE", "REDIRECTED") and case.chosen_hospital_id != hospital_id:
        rec = recommend.recommend(session, (case.cur_lat, case.cur_lng), case.case_type)
        sel = next((r for r in rec.recs if r["hospital"]["id"] == hospital_id), None)
        alt = [r for r in rec.recs if r["hospital"]["id"] != hospital_id]
        _apply_switch(session, case, hospital_id, now, alt, sel)
    audit(session, "dispatcher", actor, "CHANGE", f"case:{case.code}", f"override:{reason[:40]}")
    session.commit()
    if case.status == "RECOMMENDED":
        return confirm_case(session, case.id, hospital_id, None, now)   # type: ignore[arg-type]
    session.refresh(case)
    hub.publish([f"case:{case.id}", "dispatch"], "recommendation.updated",
                {"case_id": case.id, "case_code": case.code, "status": case.status, "hospital_id": case.chosen_hospital_id})
    return case_state(session, case)


# --- location / vitals / arrival ----------------------------------------------------------------------------------------
def update_location(session: Session, case_id: int, lat: float, lng: float, event_id: str,
                    now: Optional[datetime] = None) -> dict[str, Any]:
    now = now or utcnow()
    case = get_case(session, case_id)
    if case.status in ("ARRIVED", "CLOSED"):
        return {**case_state(session, case), "ignored": True}
    if not claim_event(session, event_id, case.id, "location", {"lat": lat, "lng": lng}):  # type: ignore[arg-type]
        return {**case_state(session, case), "duplicate": True}
    case.cur_lat, case.cur_lng = lat, lng
    amb = session.get(Ambulance, case.ambulance_id)
    if amb:
        amb.lat, amb.lng, amb.updated_at = lat, lng, now
        session.add(amb)
    if case.chosen_hospital_id and case.status in ("EN_ROUTE", "REDIRECTED"):
        h = _hospital(session, case.chosen_hospital_id)
        prev = case.eta_min if case.eta_min is not None else 0.0
        # Prefer progress along the CACHED route of the chosen recommendation (keeps ETA consistent with
        # what the crew saw); fall back to a fresh estimate when the ambulance is off the route.
        rec = _find_rec(case, h.id)
        e = None
        if rec and rec["route"]["coords"] and rec["eta_min"]:
            frac, off_m = geo.fraction_along([tuple(c) for c in rec["route"]["coords"]], lat, lng)
            if off_m <= config.ROUTE_SNAP_M * 2:
                total = rec["eta_min"]
                band = rec["eta_band"]
                rem = max(total * (1 - frac), 0.0)
                e = etam.ETAResult(rem, band[0] * rem / total, band[1] * rem / total, 0.0)
        if e is None:
            e = etam.get_eta((lat, lng), (h.lat, h.lng), _cfg_ctx(session))
        case.eta_min, case.eta_band_min, case.eta_band_max = e.eta_min, e.band_min, e.band_max
        since = (now - (case.last_alert_update_at or case.created_at)).total_seconds()
        drift = abs(e.eta_min - prev) * 60.0
        t5 = e.eta_min <= config.T_MINUS_MIN and not case.t5_sent
        if drift > config.ETA_DRIFT_S or since >= config.PREALERT_UPDATE_S or t5:
            case.last_alert_update_at = now
            view = privacy.build_hospital_view(case, _label(session, case))
            pa = primary_alert(session, case.id, case.chosen_hospital_id)
            if pa:
                pa.payload = view
                session.add(pa)
            if t5:
                case.t5_sent = True
            hub.publish([f"hospital:{h.id}", f"case:{case.id}", "dispatch"], "eta.updated",
                        {"case_id": case.id, "case_code": case.code, "hospital_id": h.id, "payload": view,
                         "t_minus_5": t5, "eta_min": round(e.eta_min, 1)})
    session.add(case)
    session.commit()
    suggestion = evaluate_redirect(session, case, "periodic", now)
    session.refresh(case)
    return {**case_state(session, case), "redirect_suggestion": case.redirect_suggestion if suggestion is None else suggestion}


def add_vitals(session: Session, case_id: int, vitals: dict[str, Any], event_id: Optional[str] = None,
               now: Optional[datetime] = None) -> dict[str, Any]:
    now = now or utcnow()
    case = get_case(session, case_id)
    if case.status in ("ARRIVED", "CLOSED"):
        raise conflict("case is already closed")
    clean = privacy.clean_vitals(vitals)
    if not clean:
        raise bad_request("no vitals provided")
    if not claim_event(session, event_id, case.id, "vitals", clean):  # type: ignore[arg-type]
        return {**case_state(session, case), "duplicate": True}
    case.vitals = {**(case.vitals or {}), **clean}
    case.last_alert_update_at = now
    session.add(case)
    view = privacy.build_hospital_view(case, _label(session, case))
    pa = primary_alert(session, case.id, case.chosen_hospital_id)
    if pa:
        pa.payload = view
        session.add(pa)
    session.commit()
    if case.chosen_hospital_id:
        hub.publish([f"hospital:{case.chosen_hospital_id}", "dispatch"], "eta.updated",
                    {"case_id": case.id, "case_code": case.code, "hospital_id": case.chosen_hospital_id, "payload": view,
                     "t_minus_5": False, "eta_min": case.eta_min})
    return case_state(session, case)


def arrived(session: Session, case_id: int, event_id: Optional[str] = None, now: Optional[datetime] = None) -> dict[str, Any]:
    now = now or utcnow()
    case = get_case(session, case_id)
    if case.status in ("ARRIVED", "CLOSED"):
        return {**case_state(session, case), "duplicate": True}
    if not claim_event(session, event_id, case.id, "arrived", {}):  # type: ignore[arg-type]
        return {**case_state(session, case), "duplicate": True}
    # Evaluate GROUND TRUTH on arrival (agent 3.4): record an arrival rejection if a hard requirement is false.
    missing: list[str] = []
    if case.chosen_hospital_id:
        truth = session.get(GroundTruth, case.chosen_hospital_id)
        if truth is not None:
            missing = simulator.arrival_check(truth.model_dump(), case.case_type)
        if missing:
            case.arrival_rejection = True
            h = session.get(Hospital, case.chosen_hospital_id)
            if h:
                h.prior_adj = readiness.apply_outcome(h.prior_adj, False)   # outcome learning
                session.add(h)
    case.status = "ARRIVED"
    case.closed_at = now
    case.track_expires_at = now + timedelta(hours=config.FAMILY_TOKEN_TTL_H)
    case.redirect_suggestion = None
    session.add(case)
    for pa in session.exec(select(PreAlert).where(PreAlert.case_id == case.id, PreAlert.status.in_(("STANDBY",)))).all():  # type: ignore[attr-defined]
        pa.status = "CANCELLED"       # standby cancelled automatically on arrival at the primary
        session.add(pa)
        hub.publish([f"hospital:{pa.hospital_id}", "dispatch"], "prealert.ack",
                    {"prealert_id": pa.id, "hospital_id": pa.hospital_id, "status": "CANCELLED", "case_code": case.code})
    amb = session.get(Ambulance, case.ambulance_id)
    h = session.get(Hospital, case.chosen_hospital_id) if case.chosen_hospital_id else None
    if amb:
        amb.status = "AVAILABLE"
        if h:
            amb.lat, amb.lng = h.lat, h.lng
        session.add(amb)
    audit(session, "crew", case.ambulance_id, "CHANGE", f"case:{case.code}", "arrived")
    session.commit()
    session.refresh(case)
    log.info("case=%s event=case.closed", case.code)
    rooms = [f"case:{case.id}", "dispatch"] + ([f"hospital:{case.chosen_hospital_id}"] if case.chosen_hospital_id else [])
    hub.publish(rooms, "case.closed", {"case_id": case.id, "case_code": case.code, "status": case.status,
                                       "arrival_rejection": case.arrival_rejection, "missing": missing})
    return {**case_state(session, case), "arrival_rejection": case.arrival_rejection}


# --- hospital acknowledgement --------------------------------------------------------------------------------------------
def scan_unack(session: Session, now: Optional[datetime] = None) -> int:
    """SENT alerts past the 60 s deadline become UNACK (never treated as acceptance)."""
    now = now or utcnow()
    rows = session.exec(select(PreAlert).where(PreAlert.status == "SENT", PreAlert.ack_deadline < now)).all()  # type: ignore[operator]
    for pa in rows:
        pa.status = "UNACK"
        session.add(pa)
        case = session.get(Case, pa.case_id)
        hub.publish([f"hospital:{pa.hospital_id}", "dispatch", f"case:{pa.case_id}"], "prealert.ack",
                    {"prealert_id": pa.id, "hospital_id": pa.hospital_id, "status": "UNACK",
                     "case_code": case.code if case else None})
    if rows:
        session.commit()
    return len(rows)


def ack_prealert(session: Session, prealert_id: int, status: str, reason: Optional[str] = None,
                 event_id: Optional[str] = None, now: Optional[datetime] = None) -> dict[str, Any]:
    now = now or utcnow()
    pa = session.get(PreAlert, prealert_id)
    if pa is None:
        raise not_found("prealert")
    if pa.status in ("STANDBY", "CANCELLED"):
        raise conflict("this alert is on standby or cancelled and cannot be acknowledged", "not_ackable")
    case = get_case(session, pa.case_id)
    if not claim_event(session, event_id, case.id, "ack", {"status": status}):  # type: ignore[arg-type]
        return {"prealert_id": pa.id, "status": pa.status, "duplicate": True}
    pa.status, pa.acked_at = status, now
    h = session.get(Hospital, pa.hospital_id)
    if status == "DECLINED":
        pa.decline_reason = reason if reason in config.DECLINE_REASONS else "Other"
        if pa.hospital_id not in (case.declined_hospital_ids or []):
            case.declined_hospital_ids = list(case.declined_hospital_ids or []) + [pa.hospital_id]
    if h:
        h.prior_adj = readiness.apply_outcome(h.prior_adj, status == "ACCEPTED")   # closed feedback loop
        session.add(h)
    session.add(pa)
    session.add(case)
    audit(session, "hospital", pa.hospital_id, "CHANGE", f"case:{case.code}", f"ack:{status}")
    session.commit()
    log.info("case=%s event=prealert.%s", case.code, status.lower())
    hub.publish([f"case:{case.id}", f"hospital:{pa.hospital_id}", "dispatch"], "prealert.ack",
                {"prealert_id": pa.id, "hospital_id": pa.hospital_id, "status": status, "case_code": case.code,
                 "decline_reason": pa.decline_reason})
    suggestion = None
    if status == "DECLINED" and pa.hospital_id == case.chosen_hospital_id:
        suggestion = evaluate_redirect(session, case, "declined", now)
    return {"prealert_id": pa.id, "status": pa.status, "decline_reason": pa.decline_reason,
            "redirect_suggestion": suggestion}


# --- family + purge -------------------------------------------------------------------------------------------------------------
def family_view(session: Session, token: str, now: Optional[datetime] = None) -> dict[str, Any]:
    now = now or utcnow()
    case = session.exec(select(Case).where(Case.track_token == token)).first()
    if case is None or (case.track_expires_at and case.track_expires_at < now):
        raise not_found("tracking link")
    h = session.get(Hospital, case.chosen_hospital_id) if case.chosen_hospital_id else None
    return privacy.build_family_view(h.name if h else "To be confirmed", case.eta_min if case.status not in ("ARRIVED", "CLOSED") else 0, case.status)


def purge_closed(session: Session, now: Optional[datetime] = None, hours: float = config.PURGE_AFTER_HOURS) -> int:
    """Delete clinical fields of cases closed more than `hours` ago and null their tracking tokens."""
    now = now or utcnow()
    cutoff = privacy.purge_cutoff(now, hours)
    cases = session.exec(select(Case).where(Case.closed_at != None, Case.closed_at <= cutoff, Case.purged_at == None)).all()  # noqa: E711
    for c in cases:
        privacy.purge_case_fields(c)
        c.purged_at = now
        session.add(c)
        for pa in session.exec(select(PreAlert).where(PreAlert.case_id == c.id)).all():
            pa.payload = {"case_code": c.code}
            session.add(pa)
        audit(session, "system", "purge", "CHANGE", f"case:{c.code}", "purged")
    if cases:
        session.commit()
    return len(cases)


def close_all_active(session: Session) -> int:
    """Used by scenario presets (idempotent reset): closes open cases and purges their clinical fields now."""
    now = utcnow()
    n = 0
    for c in session.exec(select(Case).where(Case.status.in_(config.ACTIVE_CASE_STATUSES))).all():  # type: ignore[attr-defined]
        c.closed_at = now
        c.status = "ARRIVED"
        session.add(c)
        n += 1
    for pa in session.exec(select(PreAlert).where(PreAlert.status.in_(("SENT", "UNACK", "STANDBY")))).all():  # type: ignore[attr-defined]
        pa.status = "CANCELLED"
        session.add(pa)
    session.commit()
    purge_closed(session, now + timedelta(hours=config.PURGE_AFTER_HOURS + 1))
    return n
