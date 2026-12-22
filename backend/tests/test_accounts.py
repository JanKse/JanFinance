def balances(api, as_of="2026-12-31"):
    return [a["balance"] for a in api.get("/api/accounts", params={"as_of": as_of}).json()]


def transaction(account_id, type="vydavok", amount=10_00, date="2026-02-01", **extra):
    return {"account_id": account_id, "type": type, "amount": amount, "date": date, **extra}


def test_balance_counts_income_expense_and_transfer(api, add_account):
    main, savings = add_account(), add_account("Sporenie", "sporiaci", 0)
    for body in (
        transaction(main, "prijem", 50_00),
        transaction(main, "vydavok", 20_00),
        transaction(main, "prevod", 30_00, to_account_id=savings),
    ):
        assert api.post("/api/transactions", json=body).status_code == 201
    assert balances(api) == [100_00, 30_00]
    assert balances(api, "2026-01-31") == [100_00, 0]


def test_editing_and_deleting_transaction_changes_balance(api, add_account):
    main = add_account()
    id = api.post("/api/transactions", json=transaction(main)).json()["id"]
    assert api.put(f"/api/transactions/{id}", json=transaction(main, amount=1)).status_code == 200
    assert balances(api) == [99_99]
    assert api.put(f"/api/transactions/{id}", json=transaction(main, "prijem")).status_code == 422
    assert api.delete(f"/api/transactions/{id}").status_code == 204
    assert balances(api) == [100_00]


def test_invalid_transactions_are_rejected(api, add_account):
    main = add_account()
    for body, status in (
        (transaction(main, amount=0), 422),
        (transaction(main, "prevod"), 422),
        (transaction(main, "prevod", to_account_id=main), 422),
        (transaction(main, to_account_id=main), 422),
        (transaction(main, date="2025-12-31"), 422),
        (transaction(99), 404),
    ):
        assert api.post("/api/transactions", json=body).status_code == status, body
    assert api.get("/api/transactions").json() == []


def test_transaction_filters(api, add_account):
    main, other = add_account(), add_account("Hotovosť", "hotovost")
    api.post("/api/transactions", json=transaction(main, date="2026-02-01"))
    api.post(
        "/api/transactions",
        json=transaction(main, "prevod", date="2026-03-01", to_account_id=other),
    )

    def get(**params):
        return [t["date"] for t in api.get("/api/transactions", params=params).json()]

    assert get() == ["2026-03-01", "2026-02-01"]
    assert get(account_id=other) == ["2026-03-01"]
    assert get(until="2026-02-28") == ["2026-02-01"]


def test_account_in_use_is_protected(api, add_account):
    used, empty = add_account(), add_account("Prázdny")
    api.post("/api/transactions", json=transaction(used))
    assert api.delete(f"/api/accounts/{used}").status_code == 409
    assert api.delete(f"/api/accounts/{empty}").status_code == 204
    later = {"name": "Bežný", "kind": "bezny", "opening": 0, "opened_on": "2026-03-01"}
    assert api.put(f"/api/accounts/{used}", json=later).status_code == 422


def test_amounts_and_dates_have_limits(api, add_account):
    main = add_account()
    body = {"name": "X", "kind": "bezny", "opened_on": "2026-01-01"}
    for wrong in ({"opened_on": "0026-01-01"}, {"opening": 10**15}):
        assert api.post("/api/accounts", json={**body, **wrong}).status_code == 422
    assert api.post("/api/transactions", json=transaction(main, amount=10**15)).status_code == 422
    assert api.post("/api/transactions", json=transaction(10**20)).status_code == 422


def test_account_opened_later_is_not_counted_yet(api, add_account):
    add_account()
    add_account("Budúci", opening=5000_00, opened_on="2099-01-01")
    assert [a["balance"] for a in api.get("/api/accounts").json()] == [100_00, 0]
    assert api.get("/api/overview").json()["total_eur"] == 100_00
    assert api.get("/api/history").json()[-1]["total_eur"] == 100_00


def test_kind_is_fixed_while_a_plan_or_goal_needs_it(api, add_account):
    main, savings = add_account(), add_account("Sporenie", "sporiaci")
    api.put("/api/plan", json={"main_account_id": main, "monthly_expenses": 0})
    goal = api.post("/api/goals", json={"name": "A", "target": 1, "account_id": savings}).json()
    body = {"name": "X", "opening": 0, "opened_on": "2026-01-01"}

    def change(id, kind):
        return api.put(f"/api/accounts/{id}", json={**body, "kind": kind})

    assert "plán" in change(main, "sporiaci").json()["detail"]
    assert "cieľ" in change(savings, "bezny").json()["detail"]
    assert "plán" in api.delete(f"/api/accounts/{main}").json()["detail"]
    assert "cieľ" in api.delete(f"/api/accounts/{savings}").json()["detail"]
    assert change(main, "hotovost").status_code == 200

    assert api.delete("/api/plan").status_code == 204
    assert api.delete("/api/plan").status_code == 404
    api.delete(f"/api/goals/{goal['id']}")
    assert change(savings, "bezny").json()["kind"] == "bezny"
    assert api.delete(f"/api/accounts/{main}").status_code == 204
