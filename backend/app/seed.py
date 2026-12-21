"""Deterministic seed data: 15 hospitals, 6 ambulances, sim config, readiness + ground truth."""
from __future__ import annotations

import json
import random
from typing import Any

from sqlmodel import Session, SQLModel, select

from . import config, db
from .models import Ambulance, GroundTruth, Hospital, Readiness, SimConfig, utcnow
from .services import readiness as rd
from .services import simulator as sim

AMBULANCES = [  # id, operator, demo point id
    ("AMB-01", "108", "ghatkopar_east"), ("AMB-02", "PRIVATE", "andheri_west"), ("AMB-03", "108", "dadar"),
    ("AMB-04", "BMC", "kurla"), ("AMB-05", "PRIVATE", "thane_station"), ("AMB-06", "108", "colaba"),
]


def load_hospital_json() -> list[dict[str, Any]]:
    return json.loads((config.DATA_DIR / "hospitals.json").read_text(encoding="utf-8"))


def statics_from_json() -> list[sim.Static]:
    out = []
    for h in load_hospital_json():
        out.append({"id": h["id"], "tier": h["tier"], "type": h["type"], "caps": h["caps"],
                    "icu_total": h["icu_total"], "vent_total": h["vent_total"],
                    "prior_by_hour": [rd.occupancy_prior(h["type"], h["prior_base"], hr) for hr in range(24)]})
    return out


def seed_readiness(session: Session, seed: int = config.GLOBAL_SEED, hour: float = 12.0) -> None:
    """(Re)initialise hospital readiness (belief) and ground truth deterministically."""
    rng = random.Random(seed)
    for st in statics_from_json():
        truth = sim.initial_truth(st, hour, rng)
        now = utcnow()
        session.merge(GroundTruth(hospital_id=st["id"], updated_at=now, pinned=False, **truth))
        session.merge(Readiness(hospital_id=st["id"], source_tier=st["tier"], updated_at=now,
                                feed_paused=False, pinned=False, **truth))
        h = session.get(Hospital, st["id"])
        if h:
            h.prior_adj = 0.0
            session.add(h)
    session.commit()


def seed_all(session: Session) -> None:
    for h in load_hospital_json():
        session.merge(Hospital(
            id=h["id"], name=h["name"], area=h["area"], lat=h["lat"], lng=h["lng"], type=h["type"], tier=h["tier"],
            caps=h["caps"], icu_total=h["icu_total"], vent_total=h["vent_total"],
            prior_by_hour=[rd.occupancy_prior(h["type"], h["prior_base"], hr) for hr in range(24)], prior_adj=0.0))
    pts = {p["id"]: p for p in json.loads((config.DATA_DIR / "demo_points.json").read_text(encoding="utf-8"))}
    for aid, op, pt in AMBULANCES:
        p = pts[pt]
        session.merge(Ambulance(id=aid, operator=op, lat=p["lat"], lng=p["lng"], status="AVAILABLE",
                                label=f"{aid} ops line ({op})", updated_at=utcnow()))
    if session.get(SimConfig, 1) is None:
        session.add(SimConfig(id=1))
    session.commit()
    seed_readiness(session)


def seed_if_empty() -> None:
    db.init_db()
    with Session(db.get_engine()) as s:
        if s.exec(select(Hospital)).first() is None:
            seed_all(s)


def reset_db() -> None:
    """`make seed`: drop everything and reseed."""
    SQLModel.metadata.drop_all(db.get_engine())
    db.init_db()
    with Session(db.get_engine()) as s:
        seed_all(s)


if __name__ == "__main__":
    reset_db()
    print("database reset and seeded")
