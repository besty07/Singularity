"""Pydantic request/response bodies."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from . import config


def _coord_checks(lat: float, lng: float) -> None:
    lat_min, lat_max, lng_min, lng_max = config.MUMBAI_BBOX
    if not (lat_min <= lat <= lat_max and lng_min <= lng <= lng_max):
        raise ValueError("coordinates outside the supported city area")


class CaseCreate(BaseModel):
    ambulance_id: str
    lat: Optional[float] = None
    lng: Optional[float] = None
    case_type: str
    severity: Literal["critical", "serious"] = "critical"
    age_band: Optional[str] = None
    sex: Optional[Literal["M", "F", "O"]] = None
    event_id: Optional[str] = None

    @field_validator("case_type")
    @classmethod
    def _ct(cls, v: str) -> str:
        v = config.CASE_TYPE_ALIASES.get(v, v)
        if v not in config.CASE_TYPES:
            raise ValueError(f"case_type must be one of {config.CASE_TYPES}")
        return v

    @field_validator("age_band")
    @classmethod
    def _ab(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in config.AGE_BANDS:
            raise ValueError(f"age_band must be one of {config.AGE_BANDS}")
        return v

    def check(self) -> None:
        if (self.lat is None) != (self.lng is None):
            raise ValueError("lat and lng must be given together")
        if self.lat is not None and self.lng is not None:
            _coord_checks(self.lat, self.lng)


class ConfirmBody(BaseModel):
    hospital_id: str
    event_id: Optional[str] = None


class LocationBody(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    ts: Optional[float] = None
    event_id: str


class VitalsBody(BaseModel):
    hr: Optional[int] = Field(default=None, ge=0, le=300)
    bp: Optional[int] = Field(default=None, ge=0, le=300)      # systolic
    spo2: Optional[int] = Field(default=None, ge=0, le=100)
    gcs: Optional[int] = Field(default=None, ge=3, le=15)
    event_id: Optional[str] = None


class EventBody(BaseModel):
    event_id: Optional[str] = None


class OverrideBody(BaseModel):
    hospital_id: str
    reason: str
    event_id: Optional[str] = None


class AckBody(BaseModel):
    status: Literal["ACCEPTED", "DECLINED"]
    reason: Optional[str] = None
    event_id: Optional[str] = None


class ReadinessPatch(BaseModel):
    icu_free: Optional[int] = Field(default=None, ge=0, le=500)
    vent_free: Optional[int] = Field(default=None, ge=0, le=500)
    specialists: Optional[dict[str, bool]] = None
    cath_ready: Optional[bool] = None
    ct_ready: Optional[bool] = None
    neurologist: Optional[bool] = None
    cardiologist: Optional[bool] = None
    trauma_team: Optional[bool] = None
    obgyn: Optional[bool] = None
    blood_ok: Optional[bool] = None
    diversion: Optional[bool] = None
    no_change: Optional[bool] = None
    actor: Optional[str] = None


class SimConfigBody(BaseModel):
    monsoon_level: Optional[int] = Field(default=None, ge=0, le=3)
    hour_override: Optional[float] = Field(default=None, ge=0, lt=24)
    clear_hour: bool = False
    network_outage: Optional[bool] = None
    speed_x: Optional[int] = Field(default=None, ge=1, le=100)
    strategy: Optional[Literal["goldenroute", "nearest"]] = None
    live_weather: Optional[bool] = None
    live_traffic: Optional[bool] = None


class DiversionBody(BaseModel):
    hospital_id: str
    diversion: bool = True


class FeedBody(BaseModel):
    hospital_id: str
    paused: bool = True


class ImpactBody(BaseModel):
    n: int = Field(default=config.IMPACT_DEFAULT_N, ge=1, le=config.IMPACT_MAX_N)
    seed: Optional[int] = None
    hour: Optional[float] = Field(default=None, ge=0, lt=24)
    monsoon_level: Optional[int] = Field(default=None, ge=0, le=3)
    source: Literal["seeded", "live"] = "seeded"


class ConfirmPhoneBody(BaseModel):
    actor: Optional[str] = "dispatcher"


class RecommendationOut(BaseModel):
    hospital: dict[str, Any]
    eta_min: float
    eta_band: list[float]
    distance_km: float
    ett: float
    p_ready: float
    tier: str
    tier_label: str
    data_age_min: float
    confidence: str
    verify_by_phone: bool
    chips: list[dict[str, str]]
    flags: list[str]
    reason: str
    relaxation: int
    route: dict[str, Any]
