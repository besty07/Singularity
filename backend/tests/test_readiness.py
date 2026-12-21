import pytest

from app import config
from app.services import readiness as rd
from tests.helpers import state


def test_decay_values():
    prior = 0.6
    assert rd.decay(prior, 0.95, 0, 10) == pytest.approx(0.95)                    # age 0
    assert rd.decay(prior, 0.95, 10, 10) == pytest.approx(0.6 + 0.35 * 0.5)       # one half-life
    assert rd.decay(prior, 0.95, 400, 10) == pytest.approx(prior, abs=1e-6)        # many half-lives
    assert rd.decay(prior, 0.05, 10, 10) == pytest.approx(0.6 - 0.55 * 0.5)       # unavailable decays UP to prior


def test_tier_p0():
    assert rd.p0("A", True) == 0.95 and rd.p0("A", False) == 0.05
    assert rd.p0("B", True) == 0.85 and rd.p0("B", False) == 0.05


def test_tier_c_is_prior_only_and_learns():
    h = state(tier="C", prior=0.6)
    p = rd.p_resource("cath_ready", h, 9)
    assert p == pytest.approx(0.6 ** 0.5)
    adj = 0.0
    for _ in range(3):
        adj = rd.apply_outcome(adj, False)
    assert adj == pytest.approx(-0.09)
    assert rd.hospital_prior([0.6] * 24, 9, adj) == pytest.approx(0.51)
    for _ in range(100):
        adj = rd.apply_outcome(adj, False)
    assert rd.hospital_prior([0.6] * 24, 9, adj) == config.PRIOR_MIN                # clamped
    for _ in range(100):
        adj = rd.apply_outcome(adj, True)
    assert rd.hospital_prior([0.6] * 24, 9, adj) == config.PRIOR_MAX


def test_T3_tier_a_silent_30_min_becomes_predicted():
    fresh = state(tier="A", age=0.2)
    stale = state(tier="A", age=30)
    reqs = config.CASE_REQUIREMENTS["cardiac"]["hard"]
    pf, ps = rd.p_ready(fresh, reqs, 9), rd.p_ready(stale, reqs, 9)
    assert pf.eff_tier == "A" and ps.eff_tier == "C"            # LIVE -> PREDICTED
    prior_only = 0.6  # two staff resources: (0.6**0.5)**2
    assert abs(ps.p - prior_only) < abs(pf.p - prior_only)      # P falls toward the prior
    assert ps.p < pf.p


def test_structural_capability_missing_is_zero():
    h = state(caps={"cath": False, "ct_stroke": True, "trauma": True, "neuro_surgery": True, "ob_nicu": True, "blood_bank": True})
    pr = rd.p_ready(h, config.CASE_REQUIREMENTS["cardiac"]["hard"], 9)
    assert pr.p == 0.0 and pr.cap_missing


def test_unavailable_resource_drops_p():
    h = state(tier="A", ct_ready=False)
    assert rd.p_resource("ct_ready", h, 9) == pytest.approx(0.05, abs=0.01) or rd.p_resource("ct_ready", h, 9) < 0.1
