"""SQLModel tables (PRD 12.3). Deliberately contains NO personal-identifier columns (PRD 9.2)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import JSON, Column
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)  # naive UTC, stored as such


class Hospital(SQLModel, table=True):
    __tablename__ = "hospital"
    id: str = Field(primary_key=True)
    name: str
    area: str
    lat: float
    lng: float
    type: str                       # BMC / GOVT / PRIVATE
    tier: str                       # A / B / C (integration level)
    caps: dict[str, Any] = Field(sa_column=Column(JSON))
    icu_total: int
    vent_total: int
    prior_by_hour: list[float] = Field(sa_column=Column(JSON))
    prior_adj: float = 0.0          # outcome learning (agent 3.4)


class _ReadinessFields(SQLModel):
    icu_free: int = 0
    vent_free: int = 0
    cath_ready: bool = True
    ct_ready: bool = True
    neurologist: bool = True
    cardiologist: bool = True
    trauma_team: bool = True
    obgyn: bool = True
    blood_ok: bool = True
    diversion: bool = False


class Readiness(_ReadinessFields, table=True):
    """BELIEF: what the system currently knows."""
    __tablename__ = "readiness"
    hospital_id: str = Field(primary_key=True, foreign_key="hospital.id")
    source_tier: str = "C"
    updated_at: datetime = Field(default_factory=utcnow)
    feed_paused: bool = False       # sim: Tier A feed stopped (T3)
    pinned: bool = False            # sim: scenario pin; random flips disabled


class GroundTruth(_ReadinessFields, table=True):
    """HIDDEN ground truth: what is really available (never exposed through the API)."""
    __tablename__ = "ground_truth"
    hospital_id: str = Field(primary_key=True, foreign_key="hospital.id")
    updated_at: datetime = Field(default_factory=utcnow)
    pinned: bool = False


class Ambulance(SQLModel, table=True):
    __tablename__ = "ambulance"
    id: str = Field(primary_key=True)
    operator: str                   # 108 / PRIVATE / BMC
    lat: float
    lng: float
    status: str = "AVAILABLE"
    label: str = ""                 # operational contact label (not a phone number)
    updated_at: datetime = Field(default_factory=utcnow)


class Case(SQLModel, table=True):
    __tablename__ = "case"
    id: Optional[int] = Field(default=None, primary_key=True)
    code: str = Field(index=True, unique=True)
    ambulance_id: str = Field(foreign_key="ambulance.id")
    case_type: str
    severity: str = "critical"
    triage_level: str = "Red"
    origin_lat: float
    origin_lng: float
    cur_lat: float
    cur_lng: float
    age_band: Optional[str] = None
    sex: Optional[str] = None
    complaint: Optional[str] = None          # category only, purged later
    status: str = "RECOMMENDED"
    chosen_hospital_id: Optional[str] = None
    standby_hospital_id: Optional[str] = None
    declined_hospital_ids: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    track_token: Optional[str] = Field(default=None, index=True)
    track_expires_at: Optional[datetime] = None
    eta_min: Optional[float] = None
    eta_band_min: Optional[float] = None
    eta_band_max: Optional[float] = None
    recommendations: list[dict[str, Any]] = Field(default_factory=list, sa_column=Column(JSON))
    redirect_suggestion: Optional[dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    vitals: Optional[dict[str, Any]] = Field(default=None, sa_column=Column(JSON))
    override_reason: Optional[str] = None
    arrival_rejection: bool = False
    chosen_was_top: bool = True
    strategy: str = "goldenroute"
    created_at: datetime = Field(default_factory=utcnow)
    confirmed_at: Optional[datetime] = None
    last_alert_update_at: Optional[datetime] = None
    t5_sent: bool = False
    closed_at: Optional[datetime] = None
    purged_at: Optional[datetime] = None


class CaseEvent(SQLModel, table=True):
    __tablename__ = "case_event"
    id: str = Field(primary_key=True)        # client UUID -> idempotency key
    case_id: int = Field(index=True)
    type: str
    payload: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    ts: datetime = Field(default_factory=utcnow)


class PreAlert(SQLModel, table=True):
    __tablename__ = "prealert"
    id: Optional[int] = Field(default=None, primary_key=True)
    case_id: int = Field(index=True)
    hospital_id: str = Field(index=True)
    payload: dict[str, Any] = Field(default_factory=dict, sa_column=Column(JSON))
    status: str = "SENT"   # SENT/ACCEPTED/DECLINED/UNACK/STANDBY/CANCELLED
    decline_reason: Optional[str] = None
    sent_at: datetime = Field(default_factory=utcnow)
    ack_deadline: Optional[datetime] = None
    acked_at: Optional[datetime] = None


class SimConfig(SQLModel, table=True):
    __tablename__ = "sim_config"
    id: int = Field(default=1, primary_key=True)
    monsoon_level: int = 0
    hour_override: Optional[float] = None
    network_outage: bool = False
    speed_x: int = 1
    strategy: str = "goldenroute"     # goldenroute | nearest
    live_weather: bool = False        # use real Open-Meteo rain for the monsoon level
    live_traffic: bool = False        # use TomTom live traffic (needs GR_TOMTOM_KEY)


class AuditLog(SQLModel, table=True):
    __tablename__ = "audit_log"
    id: Optional[int] = Field(default=None, primary_key=True)
    ts: datetime = Field(default_factory=utcnow)
    actor_role: str
    actor_id: str
    action: str                       # e.g. VIEW / CHANGE
    target: str                       # e.g. case:GR-7K2 (case code only, never PII)
    detail: Optional[str] = None
