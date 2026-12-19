from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.dates import add_months, month_end
from app.models import PortfolioValue

TODAY = date.today()
THIS_MONTH = TODAY.replace(day=1)


def test_history(api, add_account):
    assert api.get("/api/history").json() == []
    start = add_months(THIS_MONTH, -2)
    main = add_account(opening=1000_00, opened_on=start.isoformat())
    second_month = add_months(THIS_MONTH, -1)
    czk = add_account("Koruny", opening=2500_00, currency="CZK", opened_on=second_month.isoformat())
    car = api.post("/api/cars", json={"name": "Octavia"}).json()["id"]

    def add(day, type, amount, **extra):
        body = {"date": day.isoformat(), "type": type, "amount": amount, "account_id": main}
        assert api.post("/api/transactions", json={**body, **extra}).status_code == 201

    add(month_end(start), "prijem", 500_00)
    add(second_month, "vydavok", 100_00)
    add(second_month, "prevod", 10_00, to_account_id=czk, to_amount=250_00)
    cost = {"date": TODAY.isoformat(), "amount": 250_00, "account_id": czk, "kind": "stk"}
    assert api.post(f"/api/cars/{car}/costs", json=cost).status_code == 201

    async def store_portfolio():
        async with AsyncSession(api.app.state.engine) as session:
            for day, total in ((second_month, 125_00), (TODAY, 250_00)):
                session.add(PortfolioValue(date=day, currency="USD", total=total, cash=0))
            await session.commit()

    api.portal.call(store_portfolio)
    points = api.get("/api/history").json()
    assert [p["month"] for p in points] == [
        start.isoformat(),
        second_month.isoformat(),
        THIS_MONTH.isoformat(),
    ]
    assert [p["date"] for p in points] == [
        month_end(start).isoformat(),
        month_end(second_month).isoformat(),
        TODAY.isoformat(),
    ]
    assert [p["balances"] for p in points] == [
        {str(main): 1500_00},
        {str(main): 1390_00, str(czk): 2750_00},
        {str(main): 1390_00, str(czk): 2500_00},
    ]
    assert [p["investments_eur"] for p in points] == [None, 100_00, 200_00]
    assert [p["total_eur"] for p in points] == [1500_00, 1600_00, 1690_00]
    assert [p["income_eur"] for p in points] == [500_00, 0, 0]
    assert [p["expenses_eur"] for p in points] == [0, 100_00, 10_00]
    assert [p["car_eur"] for p in points] == [0, 0, 10_00]
    assert points[-1]["total_eur"] == api.get("/api/overview").json()["total_eur"]

    assert api.get("/api/history", params={"months": 1}).json() == points[-1:]
    assert api.get("/api/history", params={"months": 121}).status_code == 422


def test_interest_projection(api, add_account):
    main = add_account(opening=0)
    savings = add_account("Sporenie", "sporiaci", 12_000_00, rate=1, monthly_deposit=100_00)
    empty = add_account("Bez úroku", "sporiaci")

    def get(id, **params):
        return api.get(f"/api/accounts/{id}/interest/projection", params=params)

    data = get(savings).json()
    assert len(data) == 12
    assert data[0] == {
        "month": THIS_MONTH.isoformat(),
        "deposit": 100_00,
        "gross": 10_00,
        "tax": 1_90,
        "net": 8_10,
        "balance": 12_108_10,
    }
    api.put("/api/plan", json={"main_account_id": main, "monthly_income": 0, "monthly_expenses": 0})
    projection = api.get("/api/projection").json()
    assert [row["balance"] for row in data] == [p["balances"][str(savings)] for p in projection[1:]]

    assert get(empty).json() == []
    assert get(main).status_code == 422
    assert get(99).status_code == 404
    assert get(savings, months=121).status_code == 422
