import time

from app import config
from app.services import matching, recommend
from app.services import hospital_ops
from tests.helpers import cand, state

GHATKOPAR = (19.0980, 72.9200)


def _set_cfg(session, hour=9.0, rain=0):
    cfg = recommend.get_sim_config(session)
    cfg.hour_override, cfg.monsoon_level = hour, rain
    session.add(cfg)
    session.commit()


def test_T1_nearest_without_cath_excluded(session):
    from app.services import scenarios
    scenarios.chest_pain_ghatkopar_peak(session)
    out = recommend.recommend(session, GHATKOPAR, "cardiac")
    ids = [r["hospital"]["id"] for r in out.recs]
    assert "H10" not in ids                                           # Rajawadi excluded
    top = out.match.ranked[0].hospital
    assert top.caps["cath"] is True                                    # cath-capable winner
    assert out.recs[0]["reason"] and "heart attack" in out.recs[0]["reason"].lower()
    nearest = out.match.nearest
    assert nearest.hospital.id == "H10"
    assert out.match.ranked[0].ett < nearest.ett                      # lower ETT than nearest-first
    assert any(e.hospital_id == "H10" and e.reason == "nocap" for e in out.match.exclusions)


def test_T2_ct_off_removes_hospital_for_stroke(session):
    _set_cfg(session, 14.0)
    first = recommend.recommend(session, (19.1215, 72.8410), "stroke")
    best = first.recs[0]["hospital"]["id"]
    hospital_ops.patch_readiness(session, best, {"ct_ready": False})
    second = recommend.recommend(session, (19.1215, 72.8410), "stroke")
    assert best not in [r["hospital"]["id"] for r in second.recs]
    assert second.recs


def test_relaxation_ladder_never_empty():
    nocath = {"cath": False, "ct_stroke": True, "trauma": True, "neuro_surgery": True, "ob_nicu": True, "blood_bank": True}
    cs = [cand(state(f"H{i}", caps=nocath), 10 + i, 0.0, missing=("cath_ready",)) for i in range(4)]
    res = matching.rank(cs, "cardiac", lambda a, b: 5.0)
    assert len(res.ranked) == 1 and res.relaxation == 3
    assert "STABILISE FIRST" in res.ranked[0].flags and res.ranked[0].confidence == "Low"


def test_relaxation_low_p_step():
    cs = [cand(state("A"), 10, 0.2), cand(state("B"), 12, 0.1)]
    res = matching.rank(cs, "cardiac", lambda a, b: 5.0)
    assert res.relaxation == 2 and res.ranked[0].hospital.id == "A" and res.ranked[0].verify_by_phone


def test_diverted_excluded():
    cs = [cand(state("A", diversion=True), 5, 0.9), cand(state("B"), 15, 0.9)]
    res = matching.rank(cs, "cardiac", lambda a, b: 5.0)
    assert [r.hospital.id for r in res.ranked] == ["B"]


def test_ett_formula():
    cs = [cand(state("A"), 10, 0.5), cand(state("B"), 20, 0.5)]
    res = matching.rank(cs, "cardiac", lambda a, b: 7.0)
    a = next(r for r in res.ranked if r.hospital.id == "A")
    assert abs(a.ett - (10 + 0.5 * (7.0 + config.REDIRECT_HANDLING_MIN))) < 1e-9


def test_tie_break_prefers_higher_p():
    cs = [cand(state("fast"), 10, 0.70), cand(state("sure"), 11, 0.95)]
    res = matching.rank(cs, "cardiac", lambda a, b: 1.0)
    # ETTs are within the 2-minute window -> higher P_ready wins
    assert abs(res.ranked[0].ett - res.ranked[1].ett) < 2 or res.ranked[0].hospital.id == "sure"
    assert res.ranked[0].hospital.id == "sure"


def test_confidence_labels():
    assert matching.confidence_of(0.9, "A") == "High"
    assert matching.confidence_of(0.9, "C") == "Medium"
    assert matching.confidence_of(0.7, "B") == "Medium"
    assert matching.confidence_of(0.5, "A") == "Low"


def test_matching_latency(session):
    _set_cfg(session, 9.0)
    states = recommend.load_states(session)
    cands = recommend.build_candidates(states, GHATKOPAR, "cardiac", 9.0, 0)
    inter = recommend.inter_eta_fn(states, 9.0, 0)
    t = time.perf_counter()
    matching.rank(cands, "cardiac", inter)
    assert time.perf_counter() - t < 0.2   # target 50 ms; generous for CI laptops (T10)
