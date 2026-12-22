import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="gr_test_")
os.environ["GR_DB_PATH"] = os.path.join(_tmp, "test.db")
os.environ["GR_OSRM"] = "0"          # tests never touch the network
os.environ["GR_WEATHER"] = "0"
os.environ["GR_OSM"] = "0"
os.environ["GR_TOMTOM_KEY"] = ""

import pytest  # noqa: E402
from sqlmodel import Session  # noqa: E402

from app import db, seed  # noqa: E402
from app.services import routing  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    seed.reset_db()
    routing.reset_memory()
    yield


@pytest.fixture()
def session():
    with Session(db.get_engine()) as s:
        yield s
