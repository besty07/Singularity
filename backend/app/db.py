"""Engine + session helpers. SQLite file auto-created."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from . import config

_engine: Engine | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        config.DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        _engine = create_engine(
            f"sqlite:///{config.DB_PATH}", connect_args={"check_same_thread": False, "timeout": 15}
        )
    return _engine


def init_db() -> None:
    from . import models  # noqa: F401  (register tables)

    SQLModel.metadata.create_all(get_engine())
    _migrate()


def _migrate() -> None:
    """Add columns introduced after a database file was first created (SQLite has no auto-migration)."""
    from sqlalchemy import text

    with get_engine().begin() as conn:
        cols = {r[1] for r in conn.execute(text("PRAGMA table_info(sim_config)"))}
        for col in ("live_weather", "live_traffic"):
            if cols and col not in cols:
                conn.execute(text(f"ALTER TABLE sim_config ADD COLUMN {col} BOOLEAN DEFAULT 0"))


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as s:
        yield s
