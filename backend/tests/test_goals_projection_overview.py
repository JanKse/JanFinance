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


def reached(api):
    return api.get("/api/goals").json()[0]["reached_on"]


def months(count):
    return add_months(TODAY, count).isoformat()


def add_goal(api, account, target):
    api.post("/api/goals", json={"name": "A", "target": target, "account_id": account})


def test_projection_and_goal_agree_on_what_the_income_covers(api, add_account):
    main = add_account(opening=0)
    savings = add_account("Sporenie", "sporiaci", 0, monthly_deposit=300_00)
    add_goal(api, savings, 600_00)
    plan = {"main_account_id": main, "monthly_income": 1000_00, "monthly_expenses": 900_00}
    api.put("/api/plan", json=plan)
    # A third of the deposit, exactly 100 EUR.
    points = api.get("/api/projection", params={"months": 6}).json()
    assert points[6]["balances"] == {str(main): 0, str(savings): 600_00}
    assert reached(api) == months(6)
    account = api.get(f"/api/accounts/{savings}/interest/projection").json()
    assert (account[0]["deposit"], account[5]["balance"]) == (100_00, 600_00)

    api.put("/api/plan", json={**plan, "monthly_expenses": 1000_00, "minimum_income": 950_00})
    last = api.get("/api/projection", params={"months": 2}).json()[2]
    assert last["balances"] == {str(main): 0, str(savings): 0}
    assert last["pessimistic_total_eur"] == -100_00
    assert reached(api) is None


def test_payments_from_savings_and_known_future(api, add_account):
    main = add_account(opening=0)
    savings = add_account("Sporenie", "sporiaci", 0, monthly_deposit=100_00)
    add_goal(api, savings, 300_00)
    plan = {"main_account_id": main, "monthly_income": 100_00, "monthly_expenses": 0}
    api.put("/api/plan", json=plan)
    assert reached(api) == months(3)
    due = {"name": "Poplatok", "amount": 50_00, "account_id": savings, "next_due": months(0)}
    fee = api.post("/api/subscriptions", json=due).json()["id"]
    assert reached(api) == months(6)

    # The fee starts in the third month, an expense is already recorded in the first one.
    api.put(f"/api/subscriptions/{fee}", json={**due, "next_due": months(3)})
    future = {"date": months(1), "type": "vydavok", "amount": 10_00, "account_id": savings}
    api.post("/api/transactions", json=future)
    points = api.get("/api/projection", params={"months": 3}).json()
    assert [p["balances"][str(savings)] for p in points] == [0, 90_00, 190_00, 240_00]


def test_almost_reached_goal_is_not_complete(api, add_account):
    savings = add_account("Sporenie", "sporiaci", 9996_00)
    add_goal(api, savings, 10_000_00)
    assert api.get("/api/goals").json()[0]["percent"] == 99.9


def test_minimum_income_without_an_estimate(api, add_account):
    main = add_account(opening=0)
    savings = add_account("Sporenie", "sporiaci", 0, monthly_deposit=100_00)
    add_goal(api, savings, 300_00)
    plan = {"main_account_id": main, "monthly_expenses": 500_00, "minimum_income": 900_00}
    api.put("/api/plan", json=plan)
    assert api.get("/api/goals").json()[0]["pessimistic_reached_on"] == months(3)
