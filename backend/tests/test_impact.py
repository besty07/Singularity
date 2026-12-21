import math

from app import seed
from app.services import impact_sim, simulator


def _run(seed_v=42, n=40):
    statics = seed.statics_from_json()
    coords = {h["id"]: (h["lat"], h["lng"]) for h in seed.load_hospital_json()}
    world = simulator.generate_world(statics, seed_v, 18.5)
    return impact_sim.run_impact(statics, coords, world, n, seed_v, 18.5, 2)


def test_T9_structure_and_consistency():
    r = _run()
    assert r["label"] == "SIMULATED" and r["seed"] == 42 and r["n"] == 40
    for k in ("nearest_first", "goldenroute", "delta"):
        assert set(r[k]) == {"mean_ttr_min", "p90_ttr_min", "redirect_rate", "mean_redirects", "first_hospital_right_pct"}
        assert all(math.isfinite(v) for v in r[k].values())
    for k in ("nearest_first", "goldenroute"):
        assert 0.0 <= r[k]["redirect_rate"] <= 1.0
        assert r[k]["mean_redirects"] >= r[k]["redirect_rate"] - 1e-9
        assert r[k]["p90_ttr_min"] >= r[k]["mean_ttr_min"] * 0.5
        assert abs(r[k]["first_hospital_right_pct"] - 100 * (1 - r[k]["redirect_rate"])) < 0.2


def test_determinism_for_fixed_seed():
    assert _run() == _run()
    assert _run(seed_v=1) != _run(seed_v=2)


def test_world_ground_truth_shared_and_deterministic():
    statics = seed.statics_from_json()
    a, b = simulator.generate_world(statics, 7, 12.0), simulator.generate_world(statics, 7, 12.0)
    assert {k: v.truth for k, v in a.items()} == {k: v.truth for k, v in b.items()}
