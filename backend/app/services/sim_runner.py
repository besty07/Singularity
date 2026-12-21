"""Async readiness simulator loop (N12 'simulator thread'). Ground truth drifts; beliefs follow per tier."""
from __future__ import annotations

import asyncio
import logging
import random
from typing import Any

from sqlmodel import Session, select

from .. import config, db
from ..models import GroundTruth, Hospital, Readiness, utcnow
from ..ws import hub
from . import cases, recommend, simulator

log = logging.getLogger("goldenroute")
TRUTH_KEYS = ("icu_free", "vent_free", "diversion") + config.FLAG_FIELDS


def _static(h: Hospital) -> simulator.Static:
    return {"id": h.id, "tier": h.tier, "type": h.type, "caps": h.caps, "icu_total": h.icu_total,
            "vent_total": h.vent_total, "prior_by_hour": h.prior_by_hour}


class SimRunner:
    def __init__(self, seed: int = config.GLOBAL_SEED) -> None:
        self.rng = random.Random(seed)
        self.next_tick: dict[str, float] = {}
        self.pending: dict[str, list[tuple[float, dict[str, Any]]]] = {}
        self.next_refresh: dict[str, float] = {}
        self.clock = 0.0
        self.last_reeval = 0.0
        self.dirty = False

    def tick(self, session: Session, dt: float, speed_x: float = 1.0) -> int:
        """Advance simulated time by dt*speed seconds. Returns number of belief updates."""
        self.clock += dt * speed_x
        updates = 0
        rows = session.exec(select(Hospital, Readiness, GroundTruth).where(
            Hospital.id == Readiness.hospital_id, Hospital.id == GroundTruth.hospital_id)).all()
        for h, r, t in rows:
            st = _static(h)
            if self.clock >= self.next_tick.get(h.id, 0.0):
                interval, lag = simulator.a_interval_and_lag(self.rng)
                self.next_tick[h.id] = self.clock + interval
                new = simulator.step_truth({k: getattr(t, k) for k in TRUTH_KEYS}, st, self.rng, pinned=t.pinned)
                new["diversion"] = t.diversion       # diversion is controlled by staff/admin only
                for k, v in new.items():
                    setattr(t, k, v)
                t.updated_at = utcnow()
                session.add(t)
                if h.tier == "A":
                    self.pending.setdefault(h.id, []).append((self.clock + lag, dict(new)))
            if h.tier == "A" and not r.feed_paused:
                queue = self.pending.get(h.id, [])
                due = [q for q in queue if q[0] <= self.clock]
                if due:
                    snap = due[-1][1]
                    self.pending[h.id] = [q for q in queue if q[0] > self.clock]
                    for k, v in snap.items():
                        if k != "diversion":
                            setattr(r, k, v)
                    r.source_tier, r.updated_at = "A", utcnow()
                    session.add(r)
                    updates += 1
            elif h.tier == "B" and self.clock >= self.next_refresh.get(h.id, 0.0):
                self.next_refresh[h.id] = self.clock + self.rng.uniform(*config.TIER_B_REFRESH_S)
                if self.clock > 0 and not r.feed_paused:
                    for k in TRUTH_KEYS:
                        if k != "diversion":
                            setattr(r, k, getattr(t, k))
                    r.source_tier, r.updated_at = "B", utcnow()
                    session.add(r)
                    updates += 1
        session.commit()
        if updates:
            self.dirty = True
            hub.publish(["dispatch"], "readiness.updated", {"changed": updates, "name": "sim"})
        return updates


async def run_sim(stop: asyncio.Event) -> None:
    runner = SimRunner()
    while not stop.is_set():
        try:
            with Session(db.get_engine()) as s:
                cfg = recommend.get_sim_config(s)
                runner.tick(s, config.SIM_TICK_S, cfg.speed_x)
                cases.scan_unack(s)
                if runner.dirty and runner.clock - runner.last_reeval >= config.SIM_REEVAL_S:
                    runner.dirty, runner.last_reeval = False, runner.clock
                    cases.reevaluate_active(s, "readiness")
        except Exception:  # noqa: BLE001 - the simulator must never crash the server
            log.exception("simulator tick failed")
        try:
            await asyncio.wait_for(stop.wait(), config.SIM_TICK_S)
        except asyncio.TimeoutError:
            pass


async def run_purge(stop: asyncio.Event) -> None:
    while not stop.is_set():
        try:
            with Session(db.get_engine()) as s:
                n = cases.purge_closed(s)
                if n:
                    log.info("purged %d closed cases", n)
        except Exception:  # noqa: BLE001
            log.exception("purge failed")
        try:
            await asyncio.wait_for(stop.wait(), config.PURGE_INTERVAL_S)
        except asyncio.TimeoutError:
            pass
