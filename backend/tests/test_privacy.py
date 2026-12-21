from datetime import timedelta

from sqlmodel import SQLModel, select

from app import config
from app.models import Case, PreAlert, utcnow
from app.services import cases as svc
from app.services import privacy

FORBIDDEN = ("name", "phone", "mobile", "address", "aadhaar", "aadhar", "email", "dob", "birth", "id_number", "pan", "photo")


def test_no_pii_columns_in_schema():
    for table in SQLModel.metadata.tables.values():
        for col in table.columns:
            if table.name in ("hospital",) and col.name == "name":
                continue                      # a hospital's own name is not personal data
            low = col.name.lower()
            assert not any(low == f or low.endswith("_" + f) for f in FORBIDDEN), f"{table.name}.{col.name}"
    assert "patient" not in " ".join(t for t in SQLModel.metadata.tables)


def _case(session):
    c, recs = svc.create_case(session, "AMB-01", "cardiac", None, None, age_band="50-60", sex="M")
    svc.confirm_case(session, c.id, recs[0]["hospital"]["id"], "e1")
    svc.add_vitals(session, c.id, {"hr": 120, "bp": 90, "spo2": 94, "gcs": 14}, "e2")
    return svc.get_case(session, c.id)


def test_T8_hospital_view_whitelist(session):
    c = _case(session)
    for pa in session.exec(select(PreAlert).where(PreAlert.case_id == c.id)).all():
        assert set(pa.payload) <= set(privacy.HOSPITAL_VIEW_FIELDS), set(pa.payload) - set(privacy.HOSPITAL_VIEW_FIELDS)
    primary = svc.primary_alert(session, c.id, c.chosen_hospital_id)
    assert primary.payload["vitals"] == {"hr": 120, "bp": 90, "spo2": 94, "gcs": 14}
    assert primary.payload["case_code"].startswith("GR-") and len(primary.payload["case_code"]) == 6
    standby = session.exec(select(PreAlert).where(PreAlert.case_id == c.id, PreAlert.status == "STANDBY")).first()
    assert standby and standby.payload["eta_min"] is None        # no ETA commitment to the runner-up


def test_T7_family_view_keys(session):
    c = _case(session)
    v = svc.family_view(session, c.track_token)
    assert set(v) == {"hospital_name", "eta_min", "status"}


def test_purge_removes_clinical_fields(session):
    c = _case(session)
    svc.arrived(session, c.id, "e3")
    assert svc.purge_closed(session, utcnow() + timedelta(hours=1)) == 0       # not old enough
    assert svc.purge_closed(session, utcnow() + timedelta(hours=config.PURGE_AFTER_HOURS + 1)) == 1
    c = session.get(Case, c.id)
    session.refresh(c)
    assert c.vitals is None and c.complaint is None and c.age_band is None and c.track_token is None
    assert c.status == "CLOSED" and c.purged_at is not None
    for pa in session.exec(select(PreAlert).where(PreAlert.case_id == c.id)).all():
        assert set(pa.payload) <= {"case_code"}
