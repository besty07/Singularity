"""Redirect orchestration logic (PRD 8.2). Pure: decides whether to *suggest* a switch. Never auto-changes."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from .. import config
from .types import MatchResult, Ranked

NOT_READY_REASONS = ("nocap", "diversion", "lowp", "routeblocked")


@dataclass
class Decision:
    suggest: bool
    trigger: str                      # declined / not_ready / eta / none
    target: Optional[Ranked] = None
    delta_eta_min: float = 0.0        # target ETA minus current ETA ("+3 min")
    improvement_min: float = 0.0      # current ETT - target ETT


def evaluate(current_id: str, current_eta_min: Optional[float], match: MatchResult, declined: set[str],
             check_ett: bool = True) -> Decision:
    """`match` must be a re-rank from the ambulance's CURRENT position (declined hospitals excluded by caller).
    Triggers: decline and readiness loss act at once; an ETT improvement needs > HYSTERESIS_MIN (4 min)."""
    options = [r for r in match.ranked if r.hospital.id != current_id and r.hospital.id not in declined]
    if not options:
        return Decision(False, "none")
    best = options[0]
    cur_rank = next((r for r in match.ranked if r.hospital.id == current_id), None)
    cur_eta = current_eta_min if current_eta_min is not None else (cur_rank.eta.eta_min if cur_rank else best.eta.eta_min)
    delta = best.eta.eta_min - cur_eta
    if current_id in declined:
        return Decision(True, "declined", best, delta)
    excl = next((e for e in match.exclusions if e.hospital_id == current_id), None)
    if excl is not None and excl.reason in NOT_READY_REASONS:
        return Decision(True, "not_ready", best, delta)
    if check_ett and cur_rank is not None and match.ranked[0].hospital.id != current_id:
        gain = cur_rank.ett - match.ranked[0].ett
        if gain > config.HYSTERESIS_MIN:      # hysteresis: no flip-flop for small gains
            top = match.ranked[0]
            return Decision(True, "eta", top, top.eta.eta_min - cur_eta, gain)
    return Decision(False, "none")


def banner_text(current_name: str, target_name: str, delta_min: float, trigger: str) -> str:
    sign = "about the same ETA" if abs(delta_min) < 0.5 else (f"+{delta_min:.0f} min" if delta_min > 0 else f"{delta_min:.0f} min")
    why = {"declined": f"{current_name} cannot accept.", "not_ready": f"{current_name} is no longer ready.",
           "eta": f"{current_name} is now slower overall."}.get(trigger, f"{current_name} changed.")
    return f"{why} Go to {target_name}: {sign}"
