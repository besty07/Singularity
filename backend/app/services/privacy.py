"""Role-based field whitelists and purge logic (PRD 9.2). The ONLY place that builds outward-facing views."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Optional

from .. import config

HOSPITAL_VIEW_FIELDS = (
    "case_code", "case_type", "triage_level", "age_band", "sex", "complaint_category", "resources_needed",
    "eta_min", "eta_band", "ambulance_id", "crew_contact_label", "vitals", "updated_at",
)
FAMILY_VIEW_FIELDS = ("hospital_name", "eta_min", "status")
DISPATCH_CASE_FIELDS = (
    "id", "code", "case_type", "triage_level", "status", "ambulance_id", "chosen_hospital_id",
    "standby_hospital_id", "eta_min", "cur_lat", "cur_lng", "created_at", "redirect_suggestion",
)
RESOURCE_LABELS = {
    "cath_ready": "Cath lab", "cardiologist": "Cardiologist", "ct_ready": "CT scan", "neurologist": "Neurologist",
    "trauma_team": "Trauma team", "blood_ok": "Blood", "obgyn": "OB-GYN", "icu_or_vent": "ICU bed / ventilator",
    "icu_free": "ICU bed", "vent_free": "Ventilator",
}
VITAL_KEYS = ("hr", "bp", "spo2", "gcs")


def resources_needed(case_type: str) -> list[str]:
    return [RESOURCE_LABELS[r] for r in config.CASE_REQUIREMENTS[case_type]["hard"]]


def clean_vitals(v: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    if not v:
        return None
    out = {k: v[k] for k in VITAL_KEYS if v.get(k) is not None}
    return out or None


def build_hospital_view(case: Any, crew_contact_label: str = "", standby: bool = False) -> dict[str, Any]:
    """Minimum-necessary pre-alert payload (PRD 8.1). Explicit whitelist: nothing else can leak.
    Standby notices carry no ETA commitment (PRD 8.2 soft-hold)."""
    raw: dict[str, Any] = {
        "case_code": case.code,
        "case_type": case.case_type,
        "triage_level": case.triage_level,
        "age_band": case.age_band,
        "sex": case.sex,
        "complaint_category": case.complaint,
        "resources_needed": resources_needed(case.case_type),
        "eta_min": None if standby else (round(case.eta_min, 1) if case.eta_min is not None else None),
        "eta_band": None if standby or case.eta_band_min is None else
        [round(case.eta_band_min, 1), round(case.eta_band_max, 1)],
        "ambulance_id": case.ambulance_id,
        "crew_contact_label": crew_contact_label,
        "updated_at": (case.last_alert_update_at or case.created_at).isoformat() + "Z",
    }
    vit = clean_vitals(case.vitals)
    if vit:
        raw["vitals"] = vit
    return {k: raw[k] for k in HOSPITAL_VIEW_FIELDS if k in raw}


FAMILY_STATUS_TEXT = {
    "RECOMMENDED": "Ambulance is being assigned",
    "CREATED": "Ambulance is being assigned",
    "EN_ROUTE": "Ambulance is on the way to the hospital",
    "REDIRECTED": "Ambulance is on the way to the hospital",
    "ARRIVED": "Arrived at the hospital",
    "CLOSED": "Arrived at the hospital",
}


def build_family_view(hospital_name: str, eta_min: Optional[float], status: str) -> dict[str, Any]:
    """Exactly {hospital_name, eta_min, status} (T7). No clinical or identity data."""
    return {"hospital_name": hospital_name,
            "eta_min": None if eta_min is None else round(eta_min),
            "status": FAMILY_STATUS_TEXT.get(status, status)}


def build_dispatch_case_view(case: Any) -> dict[str, Any]:
    d = {k: getattr(case, k) for k in DISPATCH_CASE_FIELDS}
    d["created_at"] = case.created_at.isoformat() + "Z"
    d["eta_min"] = None if case.eta_min is None else round(case.eta_min, 1)
    d["has_vitals"] = bool(case.vitals)
    return d


def purge_cutoff(now: datetime, hours: float = config.PURGE_AFTER_HOURS) -> datetime:
    return now - timedelta(hours=hours)


def purge_case_fields(case: Any) -> None:
    """Delete clinical fields and the family token (PRD 9.2 retention). Aggregates (times, outcome) stay."""
    case.vitals = None
    case.complaint = None
    case.age_band = None
    case.sex = None
    case.recommendations = []
    case.redirect_suggestion = None
    case.track_token = None
    case.status = "CLOSED"
