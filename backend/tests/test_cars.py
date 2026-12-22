def test_car_cost_is_also_an_expense(api, add_account):
    main = add_account()
    car = api.post("/api/cars", json={"name": "Octavia"}).json()
    cost = {
        "date": "2026-02-01",
        "amount": 60_00,
        "account_id": main,
        "kind": "tankovanie",
        "litres": 40.5,
        "odometer": 120_000,
    }
    created = api.post(f"/api/cars/{car['id']}/costs", json=cost)
    assert created.status_code == 201
    assert api.get("/api/accounts").json()[0]["balance"] == 40_00
    assert api.get(f"/api/cars/{car['id']}/costs").json() == [created.json()]

    assert api.delete(f"/api/transactions/{created.json()['transaction_id']}").status_code == 204
    assert api.get(f"/api/cars/{car['id']}/costs").json() == []


def test_only_listed_cost_kinds(api, add_account):
    main = add_account()
    id = api.post("/api/cars", json={"name": "Octavia"}).json()["id"]
    cost = {"date": "2026-02-01", "amount": 1, "account_id": main}
    for kind in ("tankovanie", "servis", "stk", "pzp"):
        assert api.post(f"/api/cars/{id}/costs", json={**cost, "kind": kind}).status_code == 201
    assert api.post(f"/api/cars/{id}/costs", json={**cost, "kind": "znamka"}).status_code == 422


def test_deleting_car_keeps_expenses(api, add_account):
    main = add_account()
    id = api.post("/api/cars", json={"name": "Octavia"}).json()["id"]
    cost = {"date": "2026-02-01", "amount": 1, "account_id": main, "kind": "servis"}
    api.post(f"/api/cars/{id}/costs", json=cost)
    assert api.delete(f"/api/cars/{id}").status_code == 204
    assert len(api.get("/api/transactions").json()) == 1
    assert api.get(f"/api/cars/{id}/costs").status_code == 404


def test_editing_cost(api, add_account):
    main = add_account()
    car, other = (api.post("/api/cars", json={"name": name}).json()["id"] for name in "AB")
    body = {"date": "2026-02-01", "amount": 1, "account_id": main, "kind": "servis"}
    id = api.post(f"/api/cars/{car}/costs", json=body).json()["transaction_id"]
    body = {**body, "amount": 50_00, "kind": "tankovanie", "litres": 30.5, "odometer": 120}
    assert body.items() <= api.put(f"/api/cars/{car}/costs/{id}", json=body).json().items()
    assert api.get("/api/transactions").json()[0]["amount"] == 50_00
    assert api.put(f"/api/cars/{other}/costs/{id}", json=body).status_code == 404
