import time

from fastapi.testclient import TestClient
from sqlmodel import Session, select

from app import db
from app.main import app
from app.models import CaseEvent

client = TestClient(app)


def _create(amb="AMB-01", ct="cardiac"):
    r = client.post("/api/cases", json={"ambulance_id": amb, "case_type": ct})
    assert r.status_code == 200, r.text
    return r.json()


def test_scenario_T1_via_api():
    r = client.post("/api/sim/scenario/chest_pain_ghatkopar_peak")
    assert r.status_code == 200 and r.json()["config"]["hour_override"] == 9.0
    body = _create()
    recs = body["recommendations"]
    assert recs[0]["reason"] and recs[0]["hospital"]["id"] != "H10"
    assert "H10" not in [x["hospital"]["id"] for x in recs]
    hs = {h["id"]: h for h in client.get("/api/hospitals").json()}
    assert len(hs) == 15 and hs[recs[0]["hospital"]["id"]]["caps"]["cath"]
    # idempotent re-run
    assert client.post("/api/sim/scenario/chest_pain_ghatkopar_peak").status_code == 200


def test_end_to_end_flow_T4_T6_T7():
    client.post("/api/sim/scenario/chest_pain_ghatkopar_peak")
    body = _create()
    case, recs = body["case"], body["recommendations"]
    cid, first, second = case["id"], recs[0]["hospital"]["id"], recs[1]["hospital"]["id"]
    assert case["code"].startswith("GR-")
    r = client.post(f"/api/cases/{cid}/confirm", json={"hospital_id": first, "event_id": "c-1"})
    assert r.status_code == 200 and r.json()["status"] == "EN_ROUTE" and r.json()["track_url"].startswith("/track/")
    token = r.json()["track_url"].split("/")[-1]
    # family view: exact key set
    fam = client.get(f"/api/track/{token}").json()
    assert set(fam) == {"hospital_name", "eta_min", "status"}
    # pre-alert inbox
    alerts = client.get(f"/api/prealerts?hospital_id={first}").json()
    assert alerts[0]["status"] == "SENT" and alerts[0]["ack_deadline"]
    standby = client.get(f"/api/prealerts?hospital_id={second}").json()
    assert standby[0]["status"] == "STANDBY"
    # duplicate location ping is ignored
    loc = {"lat": 19.09, "lng": 72.91, "event_id": "loc-1"}
    assert client.post(f"/api/cases/{cid}/location", json=loc).json().get("duplicate") is None
    assert client.post(f"/api/cases/{cid}/location", json=loc).json()["duplicate"] is True
    with Session(db.get_engine()) as s:
        assert len(s.exec(select(CaseEvent).where(CaseEvent.id == "loc-1")).all()) == 1
    # T4: hospital declines -> redirect suggestion; never auto-changes destination
    t0 = time.perf_counter()
    ack = client.post(f"/api/prealerts/{alerts[0]['id']}/ack", json={"status": "DECLINED", "reason": "ICU full"}).json()
    assert ack["redirect_suggestion"]["target"]["id"] != first
    assert time.perf_counter() - t0 < 2.0
    state = client.get(f"/api/cases/{cid}").json()
    assert state["chosen_hospital"]["id"] == first and state["redirect_suggestion"]["banner"]
    target = ack["redirect_suggestion"]["target"]["id"]
    sw = client.post(f"/api/cases/{cid}/switch", json={"event_id": "sw-1"}).json()
    assert sw["chosen_hospital"]["id"] == target and sw["status"] == "REDIRECTED"
    assert client.post(f"/api/cases/{cid}/switch", json={"event_id": "sw-1"}).json()["duplicate"] is True
    assert client.get(f"/api/prealerts?hospital_id={first}").json()[0]["status"] == "DECLINED"
    new_alerts = client.get(f"/api/prealerts?hospital_id={target}").json()
    assert new_alerts[0]["status"] == "SENT"
    # vitals reach hospital view; arrival closes the case and cancels standby
    assert client.post(f"/api/cases/{cid}/vitals", json={"hr": 110, "spo2": 95}).status_code == 200
    arr = client.post(f"/api/cases/{cid}/arrived", json={"event_id": "arr-1"}).json()
    assert arr["status"] == "ARRIVED"
    assert client.get(f"/api/track/{token}").json()["status"] == "Arrived at the hospital"
    cancelled = [a for h in ("H0%d" % i for i in range(1, 10)) for a in client.get(f"/api/prealerts?hospital_id={h}").json() if a["status"] == "STANDBY"]
    assert cancelled == []


def test_unack_after_60s(session):
    from datetime import timedelta
    from app.models import utcnow
    from app.services import cases as svc
    body = _create()
    cid = body["case"]["id"]
    hid = body["recommendations"][0]["hospital"]["id"]
    client.post(f"/api/cases/{cid}/confirm", json={"hospital_id": hid})
    assert svc.scan_unack(session, utcnow()) == 0
    assert svc.scan_unack(session, utcnow() + timedelta(seconds=61)) == 1
    assert client.get(f"/api/prealerts?hospital_id={hid}").json()[0]["status"] == "UNACK"


def test_hospital_patch_and_diversion_triggers_banner():
    client.post("/api/sim/scenario/stroke_with_diversion")
    body = _create("AMB-02", "stroke")
    cid, top = body["case"]["id"], body["recommendations"][0]["hospital"]["id"]
    client.post(f"/api/cases/{cid}/confirm", json={"hospital_id": top})
    r = client.post("/api/sim/diversion", json={"hospital_id": top, "diversion": True})
    assert r.status_code == 200 and r.json()["diversion"] is True
    st = client.get(f"/api/cases/{cid}").json()
    assert st["redirect_suggestion"] and st["redirect_suggestion"]["target"]["id"] != top
    assert st["chosen_hospital"]["id"] == top        # destination unchanged until SWITCH


def test_scenarios_all_run():
    for name in ("monsoon_kurla", "tunnel_outage", "stroke_with_diversion"):
        r = client.post(f"/api/sim/scenario/{name}")
        assert r.status_code == 200, name
    assert client.get("/api/sim/config").json()["network_outage"] is False   # last scenario resets it
    r = client.post("/api/sim/scenario/tunnel_outage")
    assert client.get("/api/sim/config").json()["network_outage"] is True
    r = client.post("/api/sim/scenario/impact_peak_monsoon2").json()
    assert r["impact"]["n"] == 100 and r["impact"]["label"] == "SIMULATED"
    assert client.post("/api/sim/scenario/nope").status_code == 404


def test_structured_errors():
    r = client.post("/api/cases", json={"ambulance_id": "AMB-01", "case_type": "bogus"})
    assert r.status_code == 422 and set(r.json()["error"]) == {"code", "message"}
    r = client.post("/api/cases", json={"ambulance_id": "AMB-01", "case_type": "cardiac", "lat": 0.0, "lng": 0.0})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_coordinates"
    assert client.get("/api/cases/99999").status_code == 404
    assert client.get("/api/track/nope").json()["error"]["code"] == "not_found"
    assert client.post("/api/cases/1/override", json={"hospital_id": "H01", "reason": " "}).status_code in (400, 404)


def test_override_requires_reason_and_switches():
    body = _create()
    cid, recs = body["case"]["id"], body["recommendations"]
    client.post(f"/api/cases/{cid}/confirm", json={"hospital_id": recs[0]["hospital"]["id"]})
    assert client.post(f"/api/cases/{cid}/override", json={"hospital_id": recs[1]["hospital"]["id"], "reason": ""}).status_code == 400
    r = client.post(f"/api/cases/{cid}/override", json={"hospital_id": recs[1]["hospital"]["id"], "reason": "Road report"})
    assert r.json()["chosen_hospital"]["id"] == recs[1]["hospital"]["id"]


def test_T10_create_case_latency():
    _create()                                       # warm
    t = time.perf_counter()
    _create()
    assert time.perf_counter() - t < 1.0            # target 300 ms; generous threshold for slow CI


def test_readiness_patch_updates_belief_fresh():
    r = client.patch("/api/hospitals/H05/readiness", json={"icu_free": 7, "diversion": False})
    assert r.status_code == 200 and r.json()["readiness"]["icu_free"] == 7 and r.json()["tier"] == "B"
    assert r.json()["age_min"] < 1


def test_websocket_receives_events():
    with client.websocket_connect("/ws?role=dispatcher&id=") as ws:
        assert ws.receive_json()["type"] == "hello"
        _create()
        msg = ws.receive_json()
        assert msg["type"] == "case.created" and {"type", "ts", "data"} <= set(msg)


def test_location_eta_follows_cached_route():
    client.post("/api/sim/scenario/chest_pain_ghatkopar_peak")
    body = _create()
    rec = body["recommendations"][0]
    cid = body["case"]["id"]
    client.post(f"/api/cases/{cid}/confirm", json={"hospital_id": rec["hospital"]["id"]})
    mid = rec["route"]["coords"][len(rec["route"]["coords"]) // 2]
    r = client.post(f"/api/cases/{cid}/location", json={"lat": mid[0], "lng": mid[1], "event_id": "mid"}).json()
    assert 0.2 * rec["eta_min"] < r["eta_min"] < 0.8 * rec["eta_min"]
    assert r["redirect_suggestion"] is None            # pings alone never cause a spurious ETT banner
