from app import config
from app.services.types import Candidate, ETAResult, HospitalState, RouteOption

ALL_CAPS = {"cath": True, "ct_stroke": True, "trauma": True, "neuro_surgery": True, "ob_nicu": True, "blood_bank": True}


def belief(**over):
    b = {"icu_free": 5, "vent_free": 3, "diversion": False}
    b.update({f: True for f in config.FLAG_FIELDS})
    b.update(over)
    return b


def state(hid="H", lat=19.0, lng=72.85, tier="A", caps=None, age=0.0, prior=0.6, adj=0.0, **bel):
    return HospitalState(id=hid, name=hid, area="", lat=lat, lng=lng, type="PRIVATE", tier=tier,
                         caps=dict(caps or ALL_CAPS), icu_total=30, vent_total=18, prior_by_hour=tuple([prior] * 24),
                         prior_adj=adj, belief=belief(**bel), source_tier=tier, age_min=age)


def eta(m=10.0, risk=False):
    r = RouteOption(((19.0, 72.85), (19.01, 72.86)), m / 2, m, False)
    return ETAResult(m, m * 0.9, m * 1.1, m / 2, route_risk=risk, route=r)


def cand(hs, eta_min, p, risk=False, missing=()):
    from app.services.types import PReady
    return Candidate(hs, eta(eta_min, risk), PReady(p, {}, hs.source_tier, hs.age_min, tuple(missing)))
