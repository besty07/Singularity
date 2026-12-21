from app import config
from app.services import redirect
from app.services.types import Exclusion, MatchResult, Ranked
from tests.helpers import eta, state


def ranked(hid, ett, eta_min=10.0):
    from app.services.types import PReady
    return Ranked(state(hid), eta(eta_min), PReady(0.9, {}, "A", 0.0), ett, 8.0, 1, "High", False, 0)


def test_T4_decline_suggests_in_one_evaluation():
    m = MatchResult([ranked("B", 20, 12), ranked("C", 25)], 0, [], None)
    d = redirect.evaluate("A", 8.0, m, {"A"}, check_ett=False)
    assert d.suggest and d.trigger == "declined" and d.target.hospital.id == "B" and d.delta_eta_min == 4.0


def test_not_ready_triggers_immediately():
    m = MatchResult([ranked("B", 20)], 0, [Exclusion("A", "A", "diversion", "", 5.0)], None)
    d = redirect.evaluate("A", 5.0, m, set())
    assert d.suggest and d.trigger == "not_ready"


def test_hysteresis_three_minutes_no_flip_five_yes():
    cur = ranked("A", 30)
    small = MatchResult([ranked("B", 27), cur], 0, [], None)
    big = MatchResult([ranked("B", 25), cur], 0, [], None)
    assert not redirect.evaluate("A", 10.0, small, set()).suggest        # 3 min better: stay
    assert redirect.evaluate("A", 10.0, big, set()).suggest              # 5 min better: suggest
    edge = MatchResult([ranked("B", 26), cur], 0, [], None)              # exactly 4: not MORE than hysteresis
    assert not redirect.evaluate("A", 10.0, edge, set()).suggest
    assert config.HYSTERESIS_MIN == 4.0


def test_no_suggestion_when_current_is_best():
    m = MatchResult([ranked("A", 20), ranked("B", 40)], 0, [], None)
    assert not redirect.evaluate("A", 10.0, m, set()).suggest
