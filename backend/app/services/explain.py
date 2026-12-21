"""One-line, structured-fact explanation of a recommendation (PRD 5.2 Explainability). English only."""
from __future__ import annotations

from .types import MatchResult

CAP_PHRASE = {
    "cardiac": "cath lab and cardiologist", "stroke": "CT and neurologist",
    "trauma": "trauma team, blood and CT", "obstetric": "OB-GYN and blood", "breathing": "ICU bed or ventilator",
    "other": "ICU bed",
}
CAP_MISSING = {
    "cardiac": "no cath lab", "stroke": "no CT/stroke unit", "trauma": "no trauma centre",
    "obstetric": "no OB-GYN unit", "breathing": "no ICU", "other": "no ICU",
}


def data_phrase(eff_tier: str, age_min: float) -> str:
    if eff_tier == "A":
        return "confirmed live" if age_min < 1 else f"confirmed live {age_min:.0f} min ago"
    if eff_tier == "B":
        return f"confirmed by staff {max(age_min, 1):.0f} min ago"
    return "predicted from history (not live)"


def _plural(n: int, one: str, many: str) -> str:
    return one if n == 1 else many


def explain(match: MatchResult, case_type: str) -> str:
    if not match.ranked:
        return "No hospital data available. Go to the nearest emergency department and call ahead."
    w = match.ranked[0]
    if w.relaxation == 3:
        return (f"No hospital meets the requirements right now. {w.hospital.name} is the nearest emergency "
                "department: stabilise first and phone ahead.")
    caps = CAP_PHRASE[case_type]
    closer = [e for e in match.exclusions if e.eta_min < w.eta.eta_min]
    nearest = match.nearest
    is_nearest_ok = not closer
    lead = "Nearest hospital" if is_nearest_ok else "Nearest ready hospital"
    prefix = "Best available option (conditions relaxed): " if w.relaxation > 0 else ""
    s = f"{prefix}{lead} with {caps}, {data_phrase(w.pready.eff_tier, w.pready.age_min)}"
    if closer:
        nocap = [e for e in closer if e.reason == "nocap"]
        other = [e for e in closer if e.reason != "nocap"]
        parts = []
        if nocap:
            parts.append(f"{len(nocap)} closer {_plural(len(nocap), 'hospital has', 'hospitals have')} {CAP_MISSING[case_type]}")
        if other:
            why = {"diversion": "on diversion", "lowp": "unlikely to be ready", "routeblocked": "route flooded",
                   "window": "too far"}
            reasons = sorted({why.get(e.reason, e.reason) for e in other})
            parts.append(f"{len(other)} more {_plural(len(other), 'is', 'are')} {' / '.join(reasons)}")
        s += "; " + "; ".join(parts)
    s += "."
    if nearest and nearest.hospital.id != w.hospital.id:
        delta = w.eta.eta_min - nearest.eta.eta_min
        if delta > 0.5:
            s += f" +{delta:.0f} min vs nearest, but ready."
    return s


def short_reason(r, best, case_type: str) -> str:
    """One-liner for runner-up options."""
    gap = r.ett - best.ett
    cap = CAP_PHRASE[case_type]
    base = f"{cap.capitalize()} {data_phrase(r.pready.eff_tier, r.pready.age_min)}"
    if gap > 0.5:
        base += f"; +{gap:.0f} min expected time to treatment vs top pick"
    return base + "."
