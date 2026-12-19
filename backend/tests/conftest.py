from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.pool import StaticPool

from app import rates
from app.db import make_engine
from app.main import create_app


@pytest.fixture(autouse=True)
def fake_rate(monkeypatch):
    """Testy nikdy nevolajú skutočné API. 1 EUR = 25 CZK."""
    monkeypatch.setattr(rates, "fetch", lambda: (date(2026, 12, 18), 25.0))


@pytest.fixture
def api():
    engine = make_engine("sqlite://", poolclass=StaticPool)
    with TestClient(create_app(engine)) as client:
        yield client


@pytest.fixture
def add_account(api):
    def add(name="Bežný", kind="bezny", opening=100_00, opened_on="2026-01-01", **extra):
        body = {"name": name, "kind": kind, "opening": opening, "opened_on": opened_on, **extra}
        response = api.post("/api/accounts", json=body)
        assert response.status_code == 201, response.text
        return response.json()["id"]

    return add
