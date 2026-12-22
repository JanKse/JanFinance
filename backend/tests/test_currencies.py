from datetime import date, timedelta
from http.client import IncompleteRead
from io import BytesIO

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Currency, ExchangeRate
from app.services import exchange_rates as rates

# Kept from import time, because conftest replaces it in every test.
REAL_FETCH = rates.fetch


def test_transfer_between_currencies(api, add_account):
    eur = add_account(opening=1000_00)
    czk = add_account("Koruny", opening=0, currency="CZK")
    body = {
        "date": "2026-02-01",
        "type": "prevod",
        "amount": 100_00,
        "account_id": eur,
        "to_account_id": czk,
    }
    assert api.post("/api/transactions", json=body).status_code == 422
    assert api.post("/api/transactions", json={**body, "to_amount": 2450_00}).status_code == 201
    assert [a["balance"] for a in api.get("/api/accounts").json()] == [900_00, 2450_00]


def test_same_currency_transfer_has_one_amount(api, add_account):
    body = {
        "date": "2026-02-01",
        "type": "prevod",
        "amount": 1,
        "account_id": add_account(),
        "to_account_id": add_account(),
        "to_amount": 2,
    }
    assert api.post("/api/transactions", json=body).status_code == 422


def test_currency_is_fixed_and_limited(api, add_account):
    id = add_account()
    body = {"name": "Bežný", "kind": "bezny", "opening": 0, "opened_on": "2026-01-01"}
    assert api.put(f"/api/accounts/{id}", json={**body, "currency": "CZK"}).status_code == 422
    assert api.post("/api/accounts", json={**body, "currency": "USD"}).status_code == 422


def test_conversion_rounds_to_cents():
    rate = ExchangeRate(currency="CZK", per_eur=25.0)
    converter = rates.Converter({Currency.CZK: rate})
    assert converter.to_eur(100_00, Currency.CZK) == 4_00
    assert converter.to_eur(13, Currency.CZK) == 1
    assert converter.convert(1_00, Currency.EUR, Currency.CZK) == 25_00


def test_rate_is_cached_and_survives_outage(api, monkeypatch):
    calls = []

    def fail(_currency):
        calls.append(1)
        raise OSError

    monkeypatch.setattr(rates, "fetch", fail)
    assert api.get("/api/rates/eur-czk").status_code == 503

    async def store_yesterdays_rate():
        async with AsyncSession(api.app.state.engine) as session:
            yesterday = date.today() - timedelta(days=1)
            session.add(
                ExchangeRate(currency="CZK", fetched_on=yesterday, date=yesterday, per_eur=24.0)
            )
            await session.commit()

    api.portal.call(store_yesterdays_rate)
    assert api.get("/api/rates/eur-czk").json()["czk_per_eur"] == 24.0

    # The next requests do not wait for the broken service again.
    calls.clear()
    assert api.get("/api/rates/eur-czk").json()["czk_per_eur"] == 24.0
    assert calls == []

    rates.failed_at["CZK"] -= rates.RETRY_AFTER
    monkeypatch.setattr(rates, "fetch", lambda _currency: (date.today(), 26.0))
    assert api.get("/api/rates/eur-czk").json()["czk_per_eur"] == 26.0
    monkeypatch.setattr(rates, "fetch", fail)
    calls.clear()
    assert api.get("/api/rates/eur-czk").json()["czk_per_eur"] == 26.0
    assert calls == []


def test_malformed_rate_is_rejected(monkeypatch):
    for body in (b"[]", b"{}", b"oops", b'[{"date": "2026-12-18", "rate": 0}]'):
        monkeypatch.setattr(rates, "urlopen", lambda *_, body=body, **__: BytesIO(body))
        with pytest.raises((ValueError, LookupError)):
            REAL_FETCH("CZK")
    body = b'[{"date": "2026-12-18", "base": "EUR", "quote": "CZK", "rate": 24.5}]'
    monkeypatch.setattr(rates, "urlopen", lambda *_, **__: BytesIO(body))
    assert REAL_FETCH("CZK") == (date(2026, 12, 18), 24.5)


def test_incomplete_response_uses_the_stored_rate(api, add_account, monkeypatch):
    add_account("Koruny", currency="CZK", opening=25_00)
    assert api.get("/api/overview").json()["total_eur"] == 1_00

    async def make_old():
        async with AsyncSession(api.app.state.engine) as session:
            await session.execute(update(ExchangeRate).values(fetched_on=date(2026, 1, 1)))
            await session.commit()

    def fail(_currency):
        raise IncompleteRead(b"")

    api.portal.call(make_old)
    monkeypatch.setattr(rates, "fetch", fail)
    assert api.get("/api/overview").json()["total_eur"] == 1_00


def test_goal_is_not_saved_without_a_rate(api, add_account, monkeypatch):
    def fail(_currency):
        raise OSError

    monkeypatch.setattr(rates, "fetch", fail)
    main = add_account()
    savings = add_account("Koruny", "sporiaci", currency="CZK")
    plan = {"main_account_id": main, "monthly_expenses": 0}
    api.put("/api/plan", json=plan)
    goal = {"name": "A", "target": 1, "account_id": savings}
    assert api.post("/api/goals", json=goal).status_code == 503
    assert api.get("/api/goals").json() == []
