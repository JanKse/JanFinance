from datetime import date

import pytest

from app.dates import add_months, next_date


@pytest.mark.parametrize(
    "due, day, expected",
    [
        (date(2026, 1, 31), 31, date(2026, 2, 28)),
        (date(2026, 2, 28), 31, date(2026, 3, 31)),
        (date(2026, 12, 15), 15, date(2027, 1, 15)),
    ],
)
def test_next_date(due, day, expected):
    assert next_date(due, day) == expected


def create(api, account_id, **extra):
    body = {
        "name": "Netflix",
        "amount": 9_99,
        "next_due": "2026-01-31",
        "account_id": account_id,
        **extra,
    }
    return api.post("/api/subscriptions", json=body)


def test_paying_writes_transaction_and_moves_due_date(api, add_account):
    id = create(api, add_account()).json()["id"]
    paid = api.post(f"/api/subscriptions/{id}/pay", json={}).json()
    assert (paid["date"], paid["amount"], paid["category"]) == ("2026-01-31", 9_99, "Predplatné")
    api.post(f"/api/subscriptions/{id}/pay", json={"amount": 12_00, "date": "2026-03-02"})
    assert api.get("/api/subscriptions").json()[0]["next_due"] == "2026-03-31"
    assert api.get("/api/accounts").json()[0]["balance"] == 100_00 - 9_99 - 12_00


def test_same_due_date_cannot_be_paid_twice(api, add_account):
    sub = create(api, add_account()).json()
    api.post(f"/api/subscriptions/{sub['id']}/pay", json={})
    body = {k: v for k, v in sub.items() if k != "id"}
    assert api.put(f"/api/subscriptions/{sub['id']}", json=body).status_code == 200
    assert api.post(f"/api/subscriptions/{sub['id']}/pay", json={}).status_code == 409
    assert len(api.get("/api/transactions").json()) == 1


def test_inactive_and_invalid(api, add_account):
    main = add_account()
    id = create(api, main, active=False).json()["id"]
    assert api.post(f"/api/subscriptions/{id}/pay", json={}).status_code == 409
    assert create(api, main, due_day=15).status_code == 422
    assert create(api, 99).status_code == 404


def test_deleting_subscription_keeps_payments(api, add_account):
    id = create(api, add_account()).json()["id"]
    api.post(f"/api/subscriptions/{id}/pay", json={})
    assert api.delete(f"/api/subscriptions/{id}").status_code == 204
    assert len(api.get("/api/transactions").json()) == 1


def test_recurring_income(api, add_account):
    today = date.today()
    last_month = add_months(today.replace(day=1), -1)
    main = add_account(opening=0, opened_on=last_month.isoformat())
    assert create(api, main).json()["type"] == "vydavok"
    assert create(api, main, type="prevod").status_code == 422
    income = create(
        api,
        main,
        name="Nájomné",
        type="prijem",
        category="Príjem",
        amount=500_00,
        next_due=last_month.isoformat(),
    ).json()
    api.put("/api/plan", json={"main_account_id": main, "monthly_expenses": 0})

    overview = api.get("/api/overview").json()
    assert [row["type"] for row in overview["due_subscriptions"]] == ["vydavok", "prijem"]
    assert overview["subscriptions_eur"] == 9_99

    paid = api.post(f"/api/subscriptions/{income['id']}/pay", json={"amount": 510_00}).json()
    assert (paid["type"], paid["amount"], paid["note"]) == ("prijem", 510_00, "Nájomné")
    assert api.get("/api/accounts").json()[0]["balance"] == 510_00
    # The confirmed income is in the average, so the projection must not add it again.
    assert api.get("/api/plan").json()["income"]["amount"] == 510_00
    points = api.get("/api/projection", params={"months": 1}).json()
    assert [p["total_eur"] for p in points] == [510_00, 510_00 + 510_00 - 9_99]
