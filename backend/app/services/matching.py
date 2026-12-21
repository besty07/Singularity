"""Hospital matching: hard filters, relaxation ladder, ETT ranking, tie-breaks, confidence (PRD 5.1, 5.2).
Pure: no DB, no I/O. Inputs are fully computed Candidates."""
from __future__ import annotations

from typing import Callable, Optional

from .. import config
from . import readiness
from .types import Candidate, Exclusion, MatchResult, Ranked

InterEta = Callable[[str, str], float]


def confidence_of(p: float, eff_tier: str) -> str:
    """High (P>=0.85, Tier A/B fresh), Medium (0.6-0.85), Low (<0.6)   # PRD 5.2"""
    if p < config.CONF_MEDIUM_P:
        return "Low"
    if p >= config.CONF_HIGH_P and eff_tier in ("A", "B"):
        return "High"
    return "Medium"


def _fail_reason(c: Candidate) -> Optional[tuple[str, str]]:
    """Why a candidate fails the STRICT filters (None if it passes)."""
    if c.pready.cap_missing:
        return "nocap", ", ".join(c.pready.cap_missing)
    if c.hospital.belief.get("diversion"):
        return "diversion", "on declared diversion"
    if c.pready.p < config.P_READY_THRESHOLD:
        return "lowp", f"P_ready {c.pready.p:.2f}"
    if c.eta.route_risk:
        return "routeblocked", "all routes cross closed flood zones"
    if c.eta.eta_min > config.WINDOW_MIN:
        return "window", f"ETA {c.eta.eta_min:.0f} min exceeds window"
    return None


def _passes(c: Candidate, level: int) -> bool:
    if c.pready.cap_missing or c.hospital.belief.get("diversion"):
        return False
    if level == 0:
        return _fail_reason(c) is None
    if level == 1:      # drop reachability/window limits (route-risk hospitals allowed, flagged)
        return c.pready.p >= config.P_READY_THRESHOLD
    return c.pready.p >= config.P_READY_RELAXED  # level 2


def _t_redirect(c: Candidate, pool: list[Candidate], inter: InterEta) -> float:
    """T_redirect = ETA(i -> next-best eligible hospital) + 8 min handling   # PRD 5.2"""
    others = [o for o in pool if o.hospital.id != c.hospital.id]
    if not others:
        return config.REDIRECT_HANDLING_MIN
    return min(inter(c.hospital.id, o.hospital.id) for o in others) + config.REDIRECT_HANDLING_MIN


def _ranked(c: Candidate, pool: list[Candidate], inter: InterEta, soft: tuple[str, ...], level: int) -> Ranked:
    t_red = _t_redirect(c, pool, inter)
    ett = c.eta.eta_min + (1.0 - c.pready.p) * t_red       # PRD 5.2 ETT
    if c.eta.route_risk:
        ett += config.ROUTE_RISK_PENALTY_MIN
    conf = "Low" if level >= 2 else confidence_of(c.pready.p, c.pready.eff_tier)
    flags: list[str] = []
    if c.eta.route_risk:
        flags.append("ROUTE RISK")
    if c.eta.estimated:
        flags.append("ESTIMATED")
    if level == 3:
        flags.append("STABILISE FIRST")
    if conf == "Low":
        flags.append("VERIFY BY PHONE")
    return Ranked(c.hospital, c.eta, c.pready, ett, t_red, readiness.soft_count(c.hospital, soft), conf,
                  conf == "Low", level, flags)


def _select(items: list[Ranked], n: int) -> list[Ranked]:
    """Pick top-n by ETT with tie-break inside a 2-minute window: higher P, more soft resources, lower ETA."""
    left = sorted(items, key=lambda r: r.ett)
    out: list[Ranked] = []
    while left and len(out) < n:
        lead = left[0]
        tied = [r for r in left if r.ett - lead.ett < config.TIE_WINDOW_MIN]
        best = min(tied, key=lambda r: (-r.pready.p, -r.soft_count, r.eta.eta_min))
        out.append(best)
        left.remove(best)
    return out


def rank(candidates: list[Candidate], case_type: str, inter_eta: InterEta, top_n: int = config.TOP_N) -> MatchResult:
    """Always returns at least one recommendation when candidates is non-empty (relaxation ladder)."""
    soft = config.CASE_REQUIREMENTS[case_type]["soft"]
    ranked: list[Ranked] = []
    chosen_level: Optional[int] = None
    used: set[str] = set()
    for level in (0, 1, 2):
        elig = [c for c in candidates if _passes(c, level)]
        pool = [c for c in elig if c.hospital.id not in used]
        if not pool:
            continue
        if chosen_level is None:
            chosen_level = level
        ranked += _select([_ranked(c, elig, inter_eta, soft, level) for c in pool], top_n - len(ranked))
        used.update(r.hospital.id for r in ranked)
        if len(ranked) >= top_n:
            break
    if not ranked and candidates:
        # Step 3: nearest ER-capable hospital, STABILISE FIRST (prefer not on diversion).
        non_div = [c for c in candidates if not c.hospital.belief.get("diversion")] or candidates
        nearest = min(non_div, key=lambda c: c.eta.eta_min)
        ranked = [_ranked(nearest, candidates, inter_eta, soft, 3)]
        chosen_level = 3
    chosen_level = 3 if chosen_level is None else chosen_level
    in_rank = {r.hospital.id for r in ranked}
    excl: list[Exclusion] = []
    for c in candidates:
        if c.hospital.id in in_rank:
            continue
        reason = _fail_reason(c) or ("lowp", "ranked below top options")
        excl.append(Exclusion(c.hospital.id, c.hospital.name, reason[0], reason[1], c.eta.eta_min))
    nearest_r: Optional[Ranked] = None
    if candidates:
        n = min(candidates, key=lambda c: c.eta.eta_min)
        pool = [c for c in candidates if _passes(c, min(chosen_level, 2))] or candidates
        nearest_r = _ranked(n, pool, inter_eta, soft, 0)
        nearest_r.relaxation = 0
    return MatchResult(ranked, chosen_level, excl, nearest_r)


def nearest_first(candidates: list[Candidate], case_type: str, inter_eta: InterEta, top_n: int = config.TOP_N) -> MatchResult:
    """Baseline strategy (admin toggle / impact simulator): nearest by ETA, readiness ignored."""
    soft = config.CASE_REQUIREMENTS[case_type]["soft"]
    pool = [c for c in candidates if not c.hospital.belief.get("diversion")] or candidates
    ordered = sorted(pool, key=lambda c: c.eta.eta_min)[:top_n]
    ranked = [_ranked(c, pool, inter_eta, soft, 0) for c in ordered]
    for r in ranked:
        r.flags.append("NEAREST-FIRST")
        r.verify_by_phone = False
    return MatchResult(ranked, 0, [], ranked[0] if ranked else None)
