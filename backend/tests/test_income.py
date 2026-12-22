from datetime import date

import pytest

from app.dates import add_months, month_end

TODAY = date.today()
THIS_MONTH = TODAY.replace(day=1)
OPENED = add_months(THIS_MONTH, -12).isoformat()


@pytest.fixture
def add_income(api):
    def add(account, months_ago, amount):
        body = {
            "date": add_months(THIS_MONTH, -months_ago).isoformat(),
            "type": "prijem",
            "amount": amount,
            "account_id": account,
        }
        assert api.post("/api/transactions", json=body).status_code == 201

    return add


def test_estimate_from_recorded_income(api, add_account, add_income):
    main = add_account(opened_on=OPENED)
    czk = add_account("Koruny", opened_on=OPENED, currency="CZK")
    plan = {"main_account_id": main, "monthly_income": 1500_00, "monthly_expenses": 0}
    assert api.put("/api/plan", json=plan).json()["income"] == {
        "amount": 1500_00,
        "average": None,
        "median": None,
        "months": [],
    }
    add_income(main, 0, 9999_00)  # the current month is not finished
    assert api.get("/api/plan").json()["income"]["amount"] == 1500_00

    add_income(main, 4, 1000_00)
    add_income(main, 2, 4000_00)
    add_income(czk, 2, 2500_00)
    add_income(main, 1, 1500_00)
    income = api.get("/api/plan").json()["income"]
    # Nothing recorded three months ago counts as zero.
    assert [row["amount"] for row in income["months"]] == [1000_00, 0, 4100_00, 1500_00]
    assert income["months"][0]["month"] == add_months(THIS_MONTH, -4).isoformat()
    assert (income["average"], income["median"], income["amount"]) == (1650_00, 1250_00, 1650_00)

    changed = {**plan, "income_method": "median", "income_months": 3}
    income = api.put("/api/plan", json=changed).json()["income"]
    # The first record is older than the period, so all its months are known.
    assert [row["amount"] for row in income["months"]] == [0, 4100_00, 1500_00]
    assert income["amount"] == 1500_00
    for wrong in ({"income_months": 2}, {"income_months": 7}, {"minimum_income": -1}):
        assert api.put("/api/plan", json={**plan, **wrong}).status_code == 422


def test_months_without_income_count_as_zero(api, add_account, add_income):
    main = add_account(opened_on=OPENED)
    plan = {"main_account_id": main, "monthly_income": 3000_00, "monthly_expenses": 0}
    add_income(main, 7, 12000_00)
    # The estimate from the plan does not return after half a year without income.
    income = api.put("/api/plan", json=plan).json()["income"]
    assert (income["amount"], len(income["months"])) == (0, 6)

    add_income(main, 1, 12000_00)
    income = api.get("/api/plan").json()["income"]
    assert (income["average"], income["median"], len(income["months"])) == (2000_00, 0, 6)


def test_interest_is_not_income(api, add_account):
    main = add_account(opened_on=OPENED)
    last_month = add_months(THIS_MONTH, -1)
    savings = add_account(
        "Sporenie", "sporiaci", 12_000_00, rate=1, opened_on=last_month.isoformat()
    )
    body = {"month": last_month.isoformat()}
    assert api.post(f"/api/accounts/{savings}/interest", json=body).status_code == 201
    api.put("/api/plan", json={"main_account_id": main, "monthly_expenses": 0})
    assert api.get("/api/plan").json()["income"]["months"] == []


def test_projection_scenarios(api, add_account, add_income):
    main = add_account(opening=0, opened_on=OPENED)
    add_income(main, 1, 1000_00)
    plan = {"main_account_id": main, "monthly_expenses": 800_00}
    api.put("/api/plan", json=plan)

    def totals():
        points = api.get("/api/projection", params={"months": 2}).json()
        return [(p["total_eur"], p["pessimistic_total_eur"]) for p in points]

    assert totals() == [(1000_00, None), (1200_00, None), (1400_00, None)]
    api.put("/api/plan", json={**plan, "minimum_income": 700_00})
    assert totals() == [(1000_00, 1000_00), (1200_00, 900_00), (1400_00, 800_00)]
    api.put("/api/plan", json={**plan, "minimum_income": 5000_00})
    assert totals()[2] == (1400_00, 1400_00)


def test_goals_follow_the_income(api, add_account, add_income):
    main = add_account(opening=0, opened_on=OPENED)
    savings = add_account("Dovolenka", "sporiaci", 0, monthly_deposit=200_00)
    goal = {"name": "Dovolenka", "target": 600_00, "account_id": savings}
    goal["deadline"] = month_end(add_months(TODAY, 3)).isoformat()
    api.post("/api/goals", json=goal)

    def reached():
        row = api.get("/api/goals").json()[0]
        return row["reached_on"], row["pessimistic_reached_on"], row["on_track"]

    def after(months):
        return add_months(TODAY, months).isoformat()

    assert reached() == (after(3), None, True)
    plan = {"main_account_id": main, "monthly_expenses": 800_00, "minimum_income": 900_00}
    api.put("/api/plan", json={**plan, "minimum_income": None})
    assert reached() == (after(3), None, True)  # unknown income limits nothing
    add_income(main, 1, 1000_00)
    api.put("/api/plan", json=plan)
    # 200 EUR are left on average, but only 100 EUR with the minimum income.
    assert reached() == (after(3), after(6), True)
    api.put("/api/plan", json={**plan, "monthly_expenses": 900_00})
    assert reached() == (after(6), None, False)
