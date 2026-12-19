from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Account
from app.services.interest import pending_interest


def pending(api, id, today):
    async def load():
        async with AsyncSession(api.app.state.engine) as session:
            return await pending_interest(session, await session.get_one(Account, id), today)

    return [(r.month.month, r.gross, r.tax, r.net) for r in api.portal.call(load)]


def test_interest_is_daily_monthly_and_compounds(api, add_account):
    id = add_account("Sporenie", "sporiaci", 10_000_00, rate=3.65)
    # 3.65% a year on 10,000 EUR is exactly 1 EUR a day: January 31 EUR, tax 5.89 EUR.
    assert pending(api, id, date(2026, 1, 31)) == []
    assert pending(api, id, date(2026, 2, 1)) == [(1, 31_00, 5_89, 25_11)]
    # February: 28 days on 10,025.11 EUR is 28.07 EUR.
    assert pending(api, id, date(2026, 3, 1))[1] == (2, 28_07, 5_33, 22_74)


def test_interest_counts_balance_from_day_of_deposit(api, add_account):
    id = add_account("Sporenie", "sporiaci", 0, rate=3.65)
    body = {"date": "2026-01-22", "type": "prijem", "amount": 10_000_00, "account_id": id}
    api.post("/api/transactions", json=body)
    assert pending(api, id, date(2026, 2, 1)) == [(1, 10_00, 1_90, 8_10)]


def test_confirming_interest(api, add_account):
    id = add_account("Sporenie", "sporiaci", 10_000_00, rate=3.65)
    url = f"/api/accounts/{id}/interest"
    before = len(api.get(url).json())
    paid = api.post(url, json={"month": "2026-01-01", "net": 25_00})
    assert paid.status_code == 201
    assert (paid.json()["date"], paid.json()["amount"]) == ("2026-01-31", 25_00)
    assert len(api.get(url).json()) == before - 1
    assert api.post(url, json={"month": "2026-01-01"}).status_code == 409
    # Deleting the transaction makes the month available again.
    api.delete(f"/api/transactions/{paid.json()['id']}")
    assert len(api.get(url).json()) == before


def test_default_tax_and_savings_only_fields(api, add_account):
    add_account("EUR", "sporiaci", rate=2)
    add_account("CZK", "sporiaci", rate=2, currency="CZK")
    add_account("Vlastná", "sporiaci", rate=2, tax_rate=0)
    assert [a["tax_rate"] for a in api.get("/api/accounts").json()] == [19, 15, 0]
    body = {"name": "Bežný", "kind": "bezny", "opened_on": "2026-01-01", "rate": 1}
    assert api.post("/api/accounts", json=body).status_code == 422
