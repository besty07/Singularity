"""One-line, plain-language reason for a recommendation (PRD 5.2 Explainability). English only.
It states only what the card does NOT already show (name, time, readiness chips and data freshness are shown elsewhere)."""
from __future__ import annotations

from .types import MatchResult

CONDITION = {
    "cardiac": "a heart attack", "stroke": "a stroke", "trauma": "a serious injury",
    "obstetric": "a pregnancy emergency", "breathing": "breathing trouble", "other": "this emergency",
}
CAP_MISSING = {
    "cardiac": "no heart-attack treatment lab", "stroke": "no stroke unit", "trauma": "no trauma team",
    "obstetric": "no maternity emergency unit", "breathing": "no ICU", "other": "no ICU",
}
WHY_NOT = {"diversion": "not accepting patients", "lowp": "unlikely to be ready", "routeblocked": "cut off by flooding",
           "window": "too far away"}


def _plural(n: int, one: str, many: str) -> str:
    return one if n == 1 else many


def explain(match: MatchResult, case_type: str) -> str:
    if not match.ranked:
        return "No hospital data is available. Go to the nearest emergency room and call ahead."
    w = match.ranked[0]
    if w.relaxation == 3:
        return "No hospital can fully treat this right now. This is the nearest emergency room: stabilise the patient and phone ahead."
    closer = [e for e in match.exclusions if e.eta_min < w.eta.eta_min]
    cond = CONDITION[case_type]
    prefix = "Best option available, with some conditions relaxed. " if w.relaxation > 0 else ""
    if not closer:
        return f"{prefix}The closest hospital that can treat {cond} right now."
    nocap = [e for e in closer if e.reason == "nocap"]
    other = [e for e in closer if e.reason != "nocap"]
    parts = []
    if nocap:
        n = len(nocap)
        parts.append(f"{n} nearer {_plural(n, 'hospital has', 'hospitals have')} {CAP_MISSING[case_type]}")
    if other:
        n = len(other)
        why = sorted({WHY_NOT.get(e.reason, "not suitable") for e in other})
        parts.append(f"{n} more {_plural(n, 'is', 'are')} {' or '.join(why)}")
    text = f"{prefix}The closest hospital that can treat {cond} right now. " + "; ".join(parts).capitalize() + "."
    nearest = match.nearest
    if nearest and nearest.hospital.id != w.hospital.id:
        delta = w.eta.eta_min - nearest.eta.eta_min
        if delta > 0.5:
            text += f" It takes {delta:.0f} min longer than the nearest hospital, which cannot help."
    return text


def short_reason(r, best, case_type: str) -> str:
    """One-liner for runner-up options."""
    gap = r.ett - best.ett
    if gap > 0.5:
        return f"Takes about {gap:.0f} min longer to reach treatment than the top pick."
    return "About as good as the top pick."
