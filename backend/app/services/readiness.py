"""Readiness tiers, freshness decay and P_ready (PRD 6.1). Pure functions."""
from __future__ import annotations

from typing import Iterable

from .. import config
from .types import HospitalState, PReady


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def hospital_prior(prior_by_hour: Iterable[float], hour: float, adj: float = 0.0) -> float:
    """Tier-C prior for this hour plus learned adjustment, clamped (agent 3.4)."""
    table = tuple(prior_by_hour)
    return clamp(table[int(hour) % 24] + adj, config.PRIOR_MIN, config.PRIOR_MAX)


def resource_prior(base_prior: float, resource: str) -> float:
    """Per-resource prior derived from the hospital prior (documented assumption)."""
    exp = config.BED_PRIOR_EXPONENT if resource in config.BED_RESOURCES else config.STAFF_PRIOR_EXPONENT
    return base_prior ** exp


def p0(source_tier: str, available: bool) -> float:
    """Initial probability right after an update from tier A or B (PRD 6.1 table)."""
    return config.TIER_P0_TRUE[source_tier] if available else config.TIER_P0_FALSE


def decay(prior: float, start: float, age_min: float, half_life_min: float) -> float:
    """P(t) = prior + (p0 - prior) * 0.5^(age / half_life)   # PRD 6.1"""
    return prior + (start - prior) * 0.5 ** (max(age_min, 0.0) / half_life_min)


def effective_tier(source_tier: str, age_min: float) -> str:
    """Badge tier. Older than STALE_HALF_LIVES half-lives -> shown as PREDICTED (T3)."""
    if source_tier in config.TIER_HALF_LIFE_MIN:
        if age_min > config.STALE_HALF_LIVES * config.TIER_HALF_LIFE_MIN[source_tier]:
            return "C"
        return source_tier
    return "C"


def resource_available(resource: str, belief: dict) -> bool:
    if resource == "icu_or_vent":
        return belief.get("icu_free", 0) > 0 or belief.get("vent_free", 0) > 0
    value = belief.get(resource, False)
    if resource in ("icu_free", "vent_free"):
        return value > 0
    return bool(value)


def structural_ok(resource: str, caps: dict[str, bool]) -> bool:
    cap = config.RESOURCE_CAP.get(resource)
    return True if cap is None else bool(caps.get(cap, False))


def p_resource(resource: str, h: HospitalState, hour: float) -> float:
    if not structural_ok(resource, h.caps):
        return 0.0
    prior = resource_prior(hospital_prior(h.prior_by_hour, hour, h.prior_adj), resource)
    if h.source_tier not in config.TIER_HALF_LIFE_MIN:
        return prior                                   # Tier C: prior only
    start = p0(h.source_tier, resource_available(resource, h.belief))
    return decay(prior, start, h.age_min, config.TIER_HALF_LIFE_MIN[h.source_tier])


def p_ready(h: HospitalState, requirements: Iterable[str], hour: float) -> PReady:
    """Multi-resource P_ready = product of per-resource probabilities (independence assumed)."""
    per: dict[str, float] = {}
    prod = 1.0
    missing: list[str] = []
    for r in requirements:
        pr = p_resource(r, h, hour)
        per[r] = pr
        prod *= pr
        if not structural_ok(r, h.caps):
            missing.append(r)
    return PReady(p=prod, per_resource=per, eff_tier=effective_tier(h.source_tier, h.age_min),
                  age_min=h.age_min, cap_missing=tuple(missing))


def apply_outcome(adj: float, accepted: bool) -> float:
    """Closed feedback loop: each ACCEPT/DECLINE nudges the Tier-C prior by +/-0.03 (agent 3.4)."""
    return clamp(adj + (config.PRIOR_NUDGE if accepted else -config.PRIOR_NUDGE),
                 -config.PRIOR_ADJ_LIMIT, config.PRIOR_ADJ_LIMIT)  # effective prior is clamped to [0.2, 0.9] on read


def occupancy_prior(hospital_type: str, base: float, hour: int) -> float:
    """Prior P(bed/resource ready) for an hour: lower in busy windows (agent 3.4)."""
    delta = config.PRIOR_OFFPEAK_DELTA
    for lo, hi in config.PRIOR_PEAK_HOURS:
        if lo <= hour < hi:
            delta = config.PRIOR_PEAK_DELTA
    lo_r, hi_r = config.PRIOR_BMC_RANGE if hospital_type in ("BMC", "GOVT") else config.PRIOR_PVT_RANGE
    return clamp(base + delta, lo_r - 0.1, hi_r + 0.05)


def soft_count(h: HospitalState, soft: Iterable[str]) -> int:
    return sum(1 for r in soft if structural_ok(r, h.caps) and resource_available(r, h.belief))
