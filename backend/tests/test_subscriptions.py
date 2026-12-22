from datetime import date

import pytest

from app.dates import add_months, next_date
from app.repositories import SubscriptionPaymentRepository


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


def pay(api, id, due="2026-01-31", **extra):
    return api.post(f"/api/subscriptions/{id}/pay", json={"due": due, **extra})


def test_paying_writes_transaction_and_moves_due_date(api, add_account):
    id = create(api, add_account()).json()["id"]
    paid = pay(api, id).json()
    assert (paid["date"], paid["amount"], paid["category"]) == ("2026-01-31", 9_99, "Predplatné")
    pay(api, id, "2026-02-28", amount=12_00, date="2026-03-02")
    assert api.get("/api/subscriptions").json()[0]["next_due"] == "2026-03-31"
    assert api.get("/api/accounts").json()[0]["balance"] == 100_00 - 9_99 - 12_00


def test_same_due_date_cannot_be_paid_twice(api, add_account):
    sub = create(api, add_account()).json()
    pay(api, sub["id"])
    body = {k: v for k, v in sub.items() if k != "id"}
    assert api.put(f"/api/subscriptions/{sub['id']}", json=body).status_code == 200
    assert pay(api, sub["id"]).status_code == 409
    assert len(api.get("/api/transactions").json()) == 1


def test_repeated_request_does_not_pay_the_next_month(api, add_account):
    id = create(api, add_account()).json()["id"]
    assert [pay(api, id).status_code for _ in range(2)] == [201, 409]
    assert api.post(f"/api/subscriptions/{id}/pay", json={}).status_code == 422
    assert api.get("/api/subscriptions").json()[0]["next_due"] == "2026-02-28"
    assert len(api.get("/api/transactions").json()) == 1


def test_parallel_payment_is_a_conflict(api, add_account, monkeypatch):
    id = create(api, add_account()).json()["id"]
    pay(api, id)
    body = {**api.get("/api/subscriptions").json()[0], "next_due": "2026-01-31", "due_day": 31}
    api.put(f"/api/subscriptions/{id}", json=body)

    async def not_yet(*_):
        return False

    # Both requests checked the due date before either of them was saved.
    monkeypatch.setattr(SubscriptionPaymentRepository, "is_paid", not_yet)
    assert pay(api, id).status_code == 409
    assert len(api.get("/api/transactions").json()) == 1


def test_inactive_and_invalid(api, add_account):
    main = add_account()
    id = create(api, main, active=False).json()["id"]
    assert pay(api, id).status_code == 409
    assert create(api, main, due_day=15).status_code == 422
    assert create(api, 99).status_code == 404


def test_deleting_subscription_keeps_payments(api, add_account):
    id = create(api, add_account()).json()["id"]
    pay(api, id)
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

    paid = pay(api, income["id"], income["next_due"], amount=510_00).json()
    assert (paid["type"], paid["amount"], paid["note"]) == ("prijem", 510_00, "Nájomné")
    assert api.get("/api/accounts").json()[0]["balance"] == 510_00
    # The confirmed income is in the average, so the projection must not add it again.
    assert api.get("/api/plan").json()["income"]["amount"] == 510_00
    points = api.get("/api/projection", params={"months": 1}).json()
    assert [p["total_eur"] for p in points] == [510_00, 510_00 + 510_00 - 9_99]


def test_deleted_payment_is_offered_again(api, add_account):
    id = create(api, add_account()).json()["id"]
    first = pay(api, id).json()
    pay(api, id, "2026-02-28")
    api.delete(f"/api/transactions/{first['id']}")

    def next_due():
        return api.get("/api/subscriptions").json()[0]["next_due"]

    assert next_due() == "2026-01-31"
    assert pay(api, id).status_code == 201
    assert next_due() == "2026-03-31"  # February stays paid


def test_month_is_paid_once_even_with_another_day(api, add_account):
    sub = create(api, add_account()).json()
    pay(api, sub["id"])
    body = {**sub, "next_due": "2026-01-20", "due_day": 20}
    assert api.put(f"/api/subscriptions/{sub['id']}", json=body).status_code == 200
    assert pay(api, sub["id"], "2026-01-20").status_code == 409
