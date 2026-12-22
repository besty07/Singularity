import httpx
import pytest

from app import config
from app.services import eta as etam
from app.services import recommend, routing
from app.services.types import RouteOption

ROUTE = RouteOption(((19.0, 72.85), (19.05, 72.90)), 7.0, 15.0, False)


def test_peak_vs_night():
    assert etam.congestion_mult(9.0) == 2.0 and etam.congestion_mult(3.0) == 1.0
    assert etam.congestion_mult(19.0) == 2.2 and etam.congestion_mult(12.0) == 1.4
    peak = etam.route_eta_minutes(ROUTE, (), 0.0, 9.0, 0)
    night = etam.route_eta_minutes(ROUTE, (), 0.0, 3.0, 0)
    assert peak == pytest.approx(night * 2.0)


def test_ambulance_factor():
    assert etam.route_eta_minutes(ROUTE, (), 0.0, 3.0, 0) == pytest.approx(15.0 * config.AMBULANCE_PRIORITY)


def test_rain_levels():
    base = etam.route_eta_minutes(ROUTE, (), 0.0, 3.0, 0)
    assert etam.route_eta_minutes(ROUTE, (), 0.0, 3.0, 1) == pytest.approx(base * 1.15)
    assert etam.route_eta_minutes(ROUTE, (), 0.0, 3.0, 2) == pytest.approx(base * 1.35)
    assert etam.route_eta_minutes(ROUTE, ("kurla",), 0.0, 3.0, 2) == pytest.approx(base * 1.35 + config.FLOOD_PENALTY_MIN)


def test_corridor_boost_only_in_peak():
    assert etam.route_eta_minutes(ROUTE, (), 1.0, 9.0, 0) == pytest.approx(15 * 2.0 * 1.2 * 0.75)
    assert etam.route_eta_minutes(ROUTE, (), 1.0, 3.0, 0) == pytest.approx(15 * 0.75)


def test_band():
    r = etam.eta_from_routes([ROUTE], etam.EtaContext(9.0, 0))
    assert r.band_max == pytest.approx(r.eta_min * 1.2) and r.band_min == pytest.approx(r.eta_min * 0.8)
    r = etam.eta_from_routes([ROUTE], etam.EtaContext(3.0, 0))
    assert r.band_max == pytest.approx(r.eta_min * 1.1)


def test_flood_exclusion_level3_picks_open_alternative():
    through = RouteOption(((19.0053, 72.8300), (19.0053, 72.8417), (19.0053, 72.8600)), 3.0, 5.0, False)  # crosses Hindmata
    around = RouteOption(((18.9900, 72.8300), (18.9900, 72.8600)), 4.0, 9.0, False)
    r = etam.eta_from_routes([through, around], etam.EtaContext(3.0, 3))
    assert r.route_index == 1 and not r.route_risk and not r.flood_zones
    only = etam.eta_from_routes([through], etam.EtaContext(3.0, 3))
    assert only.route_risk and "hindmata" in only.flood_zones


def test_T5_level3_no_recommended_route_crosses_closed_zone(session):
    cfg = recommend.get_sim_config(session)
    cfg.monsoon_level, cfg.hour_override = 3, 18.0
    session.add(cfg)
    session.commit()
    out = recommend.recommend(session, (19.0653, 72.8870), "trauma")
    assert out.recs
    for r in out.recs:
        assert "ROUTE RISK" in r["flags"] or r["route"]["flood_zones"] == []
        if "ROUTE RISK" not in r["flags"]:
            from app.services import geo
            assert geo.zones_hit([tuple(c) for c in r["route"]["coords"]]) == ()


def test_fallback_when_osrm_unavailable(monkeypatch):
    monkeypatch.setattr(config, "OSRM_ENABLED", True)
    routing.reset_memory()

    def boom(*a, **k):
        raise httpx.ConnectError("offline")
    monkeypatch.setattr(routing, "fetch_osrm", boom)
    routes = routing.get_routes((19.2222, 72.9999), (19.0, 72.85), allow_network=True)
    assert routes and routes[0].estimated
    expected = routes[0].distance_km / config.BASE_SPEED_KMH * 60
    assert routes[0].duration_min == pytest.approx(expected)
    e = etam.get_eta((19.2222, 72.9999), (19.0, 72.85), etam.EtaContext(3.0, 0))
    assert e.estimated and e.eta_min > 0


def test_prebuilt_cache_is_real_routes():
    routes = routing.get_routes((19.0980, 72.9200), (19.1630, 72.9560))
    assert routes and not routes[0].estimated


def test_weather_level_mapping_and_failure(monkeypatch):
    from app.services import weather
    assert [weather.level_from_precip(x) for x in (0, 0.1, 0.5, 3, 12)] == [0, 0, 1, 2, 3]
    body = {"current": {"temperature_2m": 28.4, "precipitation": 3.2, "weather_code": 63, "wind_speed_10m": 14}}
    parsed = weather.parse(body)
    assert parsed["suggested_level"] == 2 and parsed["description"] == "Rain" and parsed["available"]
    weather.reset()
    monkeypatch.setattr(config, "WEATHER_ENABLED", True)

    class Boom(httpx.Client):
        def get(self, *a, **k):
            raise httpx.ConnectError("offline")
    out = weather.current(Boom())
    assert out["available"] is False and out["suggested_level"] == 0   # graceful, never raises
    weather.reset()


def test_live_weather_overrides_monsoon_level(session, monkeypatch):
    from app.services import weather
    cfg = recommend.get_sim_config(session)
    cfg.monsoon_level, cfg.live_weather = 0, True
    session.add(cfg)
    session.commit()
    monkeypatch.setattr(weather, "current", lambda *a, **k: {"available": True, "suggested_level": 2})
    assert recommend.effective_rain(cfg) == 2
    cfg.live_weather = False
    assert recommend.effective_rain(cfg) == 0
