import httpx
import pytest
from fastapi.testclient import TestClient

from app import config
from app.main import app
from app.services import eta as etam
from app.services import geocode, osm, recommend, traffic

client = TestClient(app)


def test_osm_parse_and_check_seed():
    body = {"elements": [
        {"type": "node", "id": 1, "lat": 19.0511, "lon": 72.8296, "tags": {"name": "Lilavati Hospital and Research Centre", "amenity": "hospital"}},
        {"type": "way", "id": 2, "center": {"lat": 19.2, "lon": 72.96}, "tags": {"name": "Jupiter Hospital", "emergency": "yes"}},
        {"type": "node", "id": 3, "lat": 19.0, "lon": 72.8, "tags": {"amenity": "hospital"}},   # unnamed: dropped
    ]}
    hs = osm.parse(body)
    assert [h["id"] for h in hs] == ["n1", "w2"] and hs[1]["emergency"] is True
    rows = osm.check_seed(hs, [{"id": "H05", "name": "Lilavati Hospital", "lat": 19.0510, "lng": 72.8295},
                               {"id": "H09", "name": "Fortis Hospital Mulund", "lat": 19.163, "lng": 72.956}])
    assert rows[0]["status"] == "match" and rows[0]["distance_m"] < 100
    assert rows[1]["status"] == "check"            # no hospital with that name nearby: flagged for review


def test_shipped_osm_cache_and_endpoints():
    r = client.get("/api/osm/hospitals").json()
    assert r["available"] and r["count"] > 100 and r["source"].startswith("OpenStreetMap")
    chk = client.get("/api/osm/check").json()
    assert chk["total"] == 15 and chk["matched"] >= 5


def test_geocode_demo_point_cache_and_fallback(monkeypatch):
    geocode.reset()
    assert client.get("/api/geocode?lat=19.098&lng=72.92").json()["name"] == "Ghatkopar East"     # curated demo point
    monkeypatch.setattr(config, "OSM_ENABLED", True)

    def boom(*a, **k):
        raise httpx.ConnectError("offline")
    monkeypatch.setattr(geocode, "fetch", boom)
    monkeypatch.setattr(geocode, "_load", lambda: {})
    out = geocode.reverse(19.15, 72.90)                                    # unknown cell + offline
    assert out["source"] == "estimate" and out["name"]
    assert client.get("/api/geocode?lat=0&lng=0").status_code == 400
    geocode.reset()


def test_geocode_pick_name():
    assert geocode.pick_name({"address": {"suburb": "Ghatkopar East", "city": "Mumbai"}}) == "Ghatkopar East"
    assert geocode.pick_name({"address": {"road": "LBS Marg", "city": "Mumbai"}}) == "LBS Marg"
    assert geocode.pick_name({"address": {}}) is None


def test_traffic_factor_and_graceful_without_key(monkeypatch):
    assert traffic.factor_from_summary({"travelTimeInSeconds": 1200, "noTrafficTravelTimeInSeconds": 600}) == pytest.approx(2.0)
    assert traffic.factor_from_summary({"travelTimeInSeconds": 400, "noTrafficTravelTimeInSeconds": 600}) == 1.0   # clamped
    assert traffic.factor_from_summary({"travelTimeInSeconds": 2688, "trafficDelayInSeconds": 526}) == pytest.approx(2688 / 2162)
    assert traffic.factor_from_summary({"travelTimeInSeconds": 926, "trafficDelayInSeconds": 0}) == 1.0
    assert traffic.factor_from_summary({}) is None
    traffic.reset()
    monkeypatch.setattr(config, "TOMTOM_KEY", "")
    assert traffic.current()["available"] is False


def test_traffic_live_factor_from_probes(monkeypatch):
    traffic.reset()
    monkeypatch.setattr(config, "TOMTOM_KEY", "test-key")

    def handler(request):
        return httpx.Response(200, json={"routes": [{"summary": {"travelTimeInSeconds": 900, "noTrafficTravelTimeInSeconds": 600}}]})
    out = traffic.current(httpx.Client(transport=httpx.MockTransport(handler)))
    assert out["available"] and out["factor"] == 1.5 and len(out["probes"]) == len(config.TRAFFIC_PROBES)
    traffic.reset()


def test_live_traffic_replaces_hour_table():
    assert etam.congestion_mult(3.0) == 1.0 and etam.congestion_mult(3.0, live=2.4) == 2.4
    assert etam.is_peak(3.0, live=2.4) and not etam.is_peak(9.0, live=1.1)
    from tests.test_eta import ROUTE
    calm = etam.route_eta_minutes(ROUTE, (), 0.0, 9.0, 0, live=1.0)
    jam = etam.route_eta_minutes(ROUTE, (), 0.0, 9.0, 0, live=2.0)
    assert jam == pytest.approx(calm * 2.0)


def test_live_traffic_toggle_needs_key_and_overview(session, monkeypatch):
    monkeypatch.setattr(config, "TOMTOM_KEY", "")
    r = client.post("/api/sim/config", json={"live_traffic": True}).json()
    assert r["live_traffic"] is False and r["traffic_key"] is False        # refused without a key
    ov = client.get("/api/overview").json()
    assert ov["traffic"]["live"] is False and ov["traffic"]["label"]
    cfg = recommend.get_sim_config(session)
    cfg.live_traffic = True
    assert recommend.effective_traffic(cfg) is None                        # no key: simulator stays in charge
