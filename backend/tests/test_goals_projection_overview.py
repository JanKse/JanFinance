from datetime import date

from app.dates import add_months
from app.services import exchange_rates as rates

TODAY = date.today()


def test_goal_progress_and_estimate(api, add_account):
    id = add_account("Dovolenka", "sporiaci", 250_00, monthly_deposit=250_00)
    body = {
        "name": "Dovolenka",
        "target": 1000_00,
        "account_id": id,
        "deadline": add_months(TODAY, 3).isoformat(),
    }
    goal = api.post("/api/goals", json=body).json()
    assert (goal["saved"], goal["remaining"], goal["percent"]) == (250_00, 750_00, 25.0)
    assert goal["reached_on"] == add_months(TODAY, 3).isoformat()
    assert goal["on_track"] is True

    body["deadline"] = add_months(TODAY, 2).isoformat()
    assert api.put(f"/api/goals/{goal['id']}", json=body).json()["on_track"] is False
    assert api.delete(f"/api/accounts/{id}").status_code == 409


def test_goal_without_deposits_is_never_reached(api, add_account):
    id = add_account("Auto", "sporiaci", 0)
    goal = api.post("/api/goals", json={"name": "Auto", "target": 1, "account_id": id}).json()
    assert (goal["reached_on"], goal["on_track"]) == (None, None)


def test_every_goal_has_its_own_savings_account(api, add_account):
    main, savings = add_account(), add_account("Sporenie", "sporiaci")
    goal = {"name": "A", "target": 1}
    assert api.post("/api/goals", json={**goal, "account_id": main}).status_code == 422
    assert api.post("/api/goals", json={**goal, "account_id": savings}).status_code == 201
    assert api.post("/api/goals", json={**goal, "account_id": savings}).status_code == 409


def test_projection(api, add_account):
    assert api.get("/api/projection").status_code == 409
    main = add_account(opening=1000_00)
    savings = add_account("Koruny", "sporiaci", 2500_00, currency="CZK", monthly_deposit=2500_00)
    api.post(
        "/api/subscriptions",
        json={"name": "Netflix", "amount": 10_00, "account_id": main, "next_due": "2026-12-01"},
    )
    plan = {"main_account_id": main, "monthly_income": 2000_00, "monthly_expenses": 1500_00}
    assert plan.items() <= api.put("/api/plan", json=plan).json().items()
    points = api.get("/api/projection", params={"months": 2}).json()
    # Monthly +2000 -1500 -10 and a deposit of 2500 CZK = 100 EUR.
    assert [p["balances"][str(main)] for p in points] == [1000_00, 1390_00, 1780_00]
    assert [p["balances"][str(savings)] for p in points] == [2500_00, 5000_00, 7500_00]
    assert [p["total_eur"] for p in points] == [1100_00, 1590_00, 2080_00]


def test_projection_adds_net_interest(api, add_account):
    main = add_account(opening=0)
    savings = add_account("Sporenie", "sporiaci", 12_000_00, rate=1)
    api.put("/api/plan", json={"main_account_id": main, "monthly_income": 0, "monthly_expenses": 0})
    points = api.get("/api/projection", params={"months": 1}).json()
    assert points[1]["balances"][str(savings)] == 12_008_10  # 10 EUR minus 19% tax


def test_overview_is_in_euros(api, add_account):
    assert api.get("/api/overview").json()["rate"] is None
    main = add_account(opening=1000_00)
    czk = add_account("Koruny", opening=2500_00, currency="CZK")
    today = TODAY.isoformat()
    api.post(
        "/api/transactions",
        json={"date": today, "type": "prijem", "amount": 500_00, "account_id": main},
    )
    car = api.post("/api/cars", json={"name": "Octavia"}).json()["id"]
    api.post(
        f"/api/cars/{car}/costs",
        json={"date": today, "amount": 1250_00, "account_id": czk, "kind": "tankovanie"},
    )
    api.post(
        "/api/subscriptions",
        json={"name": "Netflix", "amount": 250_00, "account_id": czk, "next_due": today},
    )
    data = api.get("/api/overview").json()
    assert data["rate"]["czk_per_eur"] == 25
    assert [a["balance_eur"] for a in data["accounts"]] == [1500_00, 50_00]
    assert data["total_eur"] == 1550_00
    assert (data["month_income_eur"], data["month_expenses_eur"]) == (500_00, 50_00)
    assert (data["month_car_eur"], data["subscriptions_eur"]) == (50_00, 10_00)
    assert [s["name"] for s in data["due_subscriptions"]] == ["Netflix"]


def test_euro_only_overview_works_without_rate(api, add_account, monkeypatch):
    def fail(_currency):
        raise OSError

    monkeypatch.setattr(rates, "fetch", fail)
    add_account()
    assert api.get("/api/overview").json()["total_eur"] == 100_00
