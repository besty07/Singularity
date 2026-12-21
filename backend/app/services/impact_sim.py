"""Impact Simulator (PRD 13, test T9): nearest-first vs GoldenRoute on the SAME hidden ground truth.
Pure + deterministic for a seed. SIMULATED data. Routing uses the heuristic ETA (no flood geometry)."""
from __future__ import annotations

import math
import random
from typing import Any, Optional

from .. import config
from . import eta as etam
from . import geo, matching, readiness, simulator
from .simulator import Static, WorldEntry
from .types import Candidate, HospitalState

LatLng = tuple[float, float]


def _states(statics: list[Static], coords: dict[str, LatLng], world: dict[str, WorldEntry]) -> dict[str, HospitalState]:
    out = {}
    for s in statics:
        w = world[s["id"]]
        belief = dict(w.belief if w.belief is not None else w.truth)
        out[s["id"]] = HospitalState(
            id=s["id"], name=s.get("name", s["id"]), area="", lat=coords[s["id"]][0], lng=coords[s["id"]][1],
            type=s["type"], tier=s["tier"], caps=s["caps"], icu_total=s["icu_total"], vent_total=s["vent_total"],
            prior_by_hour=tuple(s["prior_by_hour"]), prior_adj=0.0, belief=belief, source_tier=w.source_tier,
            age_min=w.age_min)
    return out


def _percentile(vals: list[float], q: float) -> float:
    s = sorted(vals)
    return s[min(len(s) - 1, max(0, math.ceil(q * len(s)) - 1))]


def sample_origin(rng: random.Random, coords: list[LatLng]) -> LatLng:
    lat_min, lat_max, lng_min, lng_max = 18.88, 19.30, 72.78, 73.10
    while True:
        p = (rng.uniform(lat_min, lat_max), rng.uniform(lng_min, lng_max))
        if not geo.point_in_polygon(p[0], p[1], config.MUMBAI_POLYGON):
            continue
        if min(geo.haversine_km(p, c) for c in coords) <= config.IMPACT_MAX_NEAREST_KM:
            return p


def _accepts(truth: dict[str, Any], case_type: str) -> bool:
    return not simulator.arrival_check(truth, case_type)


def _simulate_case(strategy: str, origin: LatLng, case_type: str, hour: float, rain: int,
                   states: dict[str, HospitalState], world: dict[str, WorldEntry]) -> tuple[float, int, bool]:
    """Returns (time_to_treatment_ready_min, redirects, first_right)."""
    reqs = config.CASE_REQUIREMENTS[case_type]["hard"]
    inter_memo: dict[tuple[str, str], float] = {}

    def inter(a: str, b: str) -> float:
        if (a, b) not in inter_memo:
            inter_memo[(a, b)] = etam.fast_eta_min((states[a].lat, states[a].lng), (states[b].lat, states[b].lng), hour, rain)
        return inter_memo[(a, b)]

    pos, t, redirects = origin, 0.0, 0
    tried: set[str] = set()
    while True:
        cands = [Candidate(s, etam.fast_eta_result(pos, (s.lat, s.lng), hour, rain), readiness.p_ready(s, reqs, hour))
                 for s in states.values() if s.id not in tried]
        if strategy == "nearest":
            pick = min(cands, key=lambda c: c.eta.eta_min)
        else:
            pick = matching.rank(cands, case_type, inter).ranked[0]
            pick = next(c for c in cands if c.hospital.id == pick.hospital.id)
        t += pick.eta.eta_min
        forced = redirects >= config.IMPACT_MAX_REDIRECTS            # cap: 4th hospital is assumed to accept
        if forced or _accepts(world[pick.hospital.id].truth, case_type):
            return t + config.DOOR_TIME_MIN, redirects, redirects == 0
        redirects += 1
        t += config.REDIRECT_HANDLING_MIN
        tried.add(pick.hospital.id)
        pos = (pick.hospital.lat, pick.hospital.lng)


def _metrics(rows: list[tuple[float, int, bool]]) -> dict[str, float]:
    ttr = [r[0] for r in rows]
    n = len(rows)
    return {
        "mean_ttr_min": round(sum(ttr) / n, 2), "p90_ttr_min": round(_percentile(ttr, 0.9), 2),
        "redirect_rate": round(sum(1 for r in rows if r[1] > 0) / n, 4),
        "mean_redirects": round(sum(r[1] for r in rows) / n, 3),
        "first_hospital_right_pct": round(100.0 * sum(1 for r in rows if r[2]) / n, 1),
    }


def run_impact(statics: list[Static], coords: dict[str, LatLng], world: dict[str, WorldEntry], n: int, seed: int,
               hour: Optional[float], rain: int, names: Optional[dict[str, str]] = None) -> dict[str, Any]:
    rng = random.Random(seed)
    states = _states(statics, coords, world)
    types, weights = zip(*config.IMPACT_CASE_WEIGHTS.items())
    pts = list(coords.values())
    rows: dict[str, list[tuple[float, int, bool]]] = {"nearest_first": [], "goldenroute": []}
    for _ in range(n):
        origin = sample_origin(rng, pts)
        ct = rng.choices(types, weights=weights)[0]
        h = hour if hour is not None else rng.uniform(0, 24)
        rows["nearest_first"].append(_simulate_case("nearest", origin, ct, h, rain, states, world))
        rows["goldenroute"].append(_simulate_case("goldenroute", origin, ct, h, rain, states, world))
    nf, gr = _metrics(rows["nearest_first"]), _metrics(rows["goldenroute"])
    delta = {k: round(gr[k] - nf[k], 4) for k in nf}
    return {"label": "SIMULATED", "seed": seed, "n": n, "hour": hour, "monsoon_level": rain,
            "nearest_first": nf, "goldenroute": gr, "delta": delta}
