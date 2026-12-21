"""Readiness simulator: hidden ground truth vs system belief (agent 3.4). Pure step functions."""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Any, Optional

from .. import config
from . import readiness

Static = dict[str, Any]   # id, tier, type, caps, icu_total, vent_total, prior_by_hour


def initial_truth(st: Static, hour: float, rng: random.Random) -> dict[str, Any]:
    """Sample a plausible ground truth. P(bed free) follows the hour prior; flags are up with the
    stationary probability of the flip process (recover / (recover + fail))."""
    prior = readiness.hospital_prior(st["prior_by_hour"], hour)
    up_p = config.FLIP_UP_P / (config.FLIP_UP_P + config.FLIP_DOWN_P)
    t: dict[str, Any] = {
        "icu_free": rng.randint(1, max(1, st["icu_total"] // 4)) if rng.random() < prior else 0,
        "vent_free": rng.randint(1, max(1, st["vent_total"] // 4)) if rng.random() < prior else 0,
        "diversion": False,
    }
    for f in config.FLAG_FIELDS:
        cap = config.RESOURCE_CAP[f]
        t[f] = bool(st["caps"].get(cap, False)) and rng.random() < up_p
    return t


def step_truth(truth: dict[str, Any], st: Static, rng: random.Random, pinned: bool = False) -> dict[str, Any]:
    """One tick: bounded random walk on beds, occasional resource flips (2% down / 10% recover)."""
    if pinned:
        return dict(truth)
    t = dict(truth)
    t["icu_free"] = int(readiness.clamp(t["icu_free"] + rng.choice((-1, 0, 0, 1)), 0, st["icu_total"]))
    t["vent_free"] = int(readiness.clamp(t["vent_free"] + rng.choice((-1, 0, 0, 1)), 0, st["vent_total"]))
    for f in config.FLAG_FIELDS:
        if not st["caps"].get(config.RESOURCE_CAP[f], False):
            t[f] = False
            continue
        if t[f] and rng.random() < config.FLIP_DOWN_P:
            t[f] = False
        elif not t[f] and rng.random() < config.FLIP_UP_P:
            t[f] = True
    return t


def a_interval_and_lag(rng: random.Random) -> tuple[float, float]:
    return rng.uniform(*config.TIER_A_TICK_S), rng.uniform(*config.TIER_A_LAG_S)


def b_interval(rng: random.Random, speed_x: float = 1.0) -> float:
    return rng.uniform(*config.TIER_B_REFRESH_S) / max(speed_x, 1.0)


def arrival_check(truth: dict[str, Any], case_type: str) -> list[str]:
    """Hard requirements that are actually FALSE in ground truth (empty list = accepted on arrival)."""
    missing = [r for r in config.CASE_REQUIREMENTS[case_type]["hard"] if not readiness.resource_available(r, truth)]
    if truth.get("diversion"):
        missing.append("diversion")
    return missing


@dataclass
class WorldEntry:
    truth: dict[str, Any]
    belief: Optional[dict[str, Any]]
    source_tier: str
    age_min: float


def generate_world(statics: list[Static], seed: int, hour: float, ticks: int = config.IMPACT_WARMUP_TICKS
                   ) -> dict[str, WorldEntry]:
    """Deterministic world snapshot: warm up the truth process, then derive each tier's belief with its
    own staleness (A: ~one tick old, B: up to one refresh period old, C: prior only)."""
    rng = random.Random(seed)
    truth = {s["id"]: initial_truth(s, hour, rng) for s in statics}
    history: dict[str, list[dict[str, Any]]] = {s["id"]: [dict(truth[s["id"]])] for s in statics}
    tick_s = sum(config.TIER_A_TICK_S) / 2.0
    for _ in range(ticks):
        for s in statics:
            truth[s["id"]] = step_truth(truth[s["id"]], s, rng)
            history[s["id"]].append(dict(truth[s["id"]]))
    out: dict[str, WorldEntry] = {}
    b_max_ticks = int(config.TIER_B_REFRESH_S[1] / tick_s)
    for s in statics:
        hist = history[s["id"]]
        cur = hist[-1]
        if s["tier"] == "A":
            k = 1
            out[s["id"]] = WorldEntry(cur, hist[max(0, len(hist) - 1 - k)], "A", k * tick_s / 60.0)
        elif s["tier"] == "B":
            k = rng.randint(0, min(b_max_ticks, len(hist) - 1))
            out[s["id"]] = WorldEntry(cur, hist[len(hist) - 1 - k], "B", k * tick_s / 60.0)
        else:
            out[s["id"]] = WorldEntry(cur, None, "C", 0.0)
    return out
