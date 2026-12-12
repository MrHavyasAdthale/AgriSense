"""Tests run against a real PostgreSQL + PostGIS database.

Set DATABASE_URL to a throwaway database (CI starts one as a service).
All tables are dropped and recreated for the test session.
"""
import os

os.environ.setdefault(
    "DATABASE_URL", "postgresql+psycopg://agrisense:agrisense@localhost:55432/agrisense_test"
)
os.environ["MQTT_ENABLED"] = "false"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import Base, SessionLocal, engine, init_db  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _schema():
    init_db()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield


@pytest.fixture
def seeded(tmp_path):
    """Runs the real seed script and returns the device tokens it generated."""
    from scripts.seed import seed

    return seed(tmp_path / "devices.json")


@pytest.fixture
def db():
    with SessionLocal() as session:
        yield session


@pytest.fixture
def client(tmp_path, monkeypatch):
    from app.config import get_settings
    from app.main import app

    monkeypatch.setattr(get_settings(), "upload_dir", tmp_path / "uploads")
    with TestClient(app) as c:
        yield c
