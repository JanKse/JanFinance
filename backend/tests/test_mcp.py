import httpx
import pytest
from mcp import Client
from pypdf import PdfWriter

from janfinance_mcp import server
from janfinance_mcp.client import MONEY, Api

# Whole numbers in the responses that are not amounts.
NOT_MONEY = {
    "account_id", "car_id", "czk_per_eur", "days_left", "due_day", "id", "income_months",
    "main_account_id", "odometer", "to_account_id", "transaction_id",
}  # fmt: skip


@pytest.fixture
def tool(api, monkeypatch):
    """Calls a tool the way Claude does, against the app with an empty database."""

    def call(name, **arguments):
        async def run():
            transport = httpx.ASGITransport(app=api.app)
            async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as http:
                monkeypatch.setattr(server, "api", Api(http))
                async with Client(server.mcp) as client:
                    return await client.call_tool(name, arguments)

        result = api.portal.call(run)
        if result.is_error:
            return result.content[0].text
        return result.structured_content

    return call


def row(datum, suma, popis="", **extra):
    return {"datum": datum, "suma": suma, "popis": popis, **extra}


@pytest.fixture
def import_rows(tool):
    def run(account, *rows, opening=100, **extra):
        closing = round(opening + sum(item["suma"] for item in rows), 2)
        return tool(
            "import_vypisu",
            **{
                "ucet": account,
                "mena": "EUR",
                "pociatocny_zostatok": opening,
                "konecny_zostatok": closing,
                "transakcie": list(rows),
                **extra,
            },
        )

    return run


def numbers(result, key="skipped"):
    return [item["row"] for item in result[key]]


def test_every_number_in_responses_is_known(api):
    """A new amount in the API would otherwise reach Claude a hundred times bigger."""
    schemas = api.app.openapi()["components"]["schemas"]
    found = set()
    for name, schema in schemas.items():
        if name.endswith(("In", "Body", "Update")):
            continue
        for field, definition in schema.get("properties", {}).items():
            options = [definition, *definition.get("anyOf", [])]
            values = [option.get("additionalProperties") or option for option in options]
            if any(isinstance(v, dict) and v.get("type") == "integer" for v in values):
                found.add(field)
    assert found - MONEY - NOT_MONEY == set()


def test_expense_is_recorded(api, tool, add_account):
    account = add_account()
    saved = tool(
        "pridaj_vydavok", suma=12.34, ucet=account, kategoria="Potraviny", datum="2026-02-01"
    )
    assert saved["amount"] == 12.34
    [stored] = api.get("/api/transactions").json()
    assert (stored["type"], stored["amount"], stored["category"]) == ("vydavok", 1234, "Potraviny")
    assert tool("zoznam_uctov")["accounts"][0]["balance"] == 87.66


def test_wrong_expense_is_rejected(api, tool, add_account):
    account = add_account()
    assert "Účet neexistuje." in tool("pridaj_vydavok", suma=1, ucet=99)
    assert "pred založením" in tool("pridaj_vydavok", suma=1, ucet=account, datum="2025-01-01")
    for amount in (0, -5, 1.234):
        assert "Error" in tool("pridaj_vydavok", suma=amount, ucet=account)
    assert api.get("/api/transactions").json() == []


def test_car_cost_is_recorded(api, tool, add_account):
    account = add_account()
    cost = {"suma": 50, "ucet": account, "druh": "tankovanie", "datum": "2026-02-01"}
    assert "žiadne auto" in tool("pridaj_naklad_na_auto", **cost)
    api.post("/api/cars", json={"name": "Fabia"})
    assert tool("pridaj_naklad_na_auto", **cost, litre=32.5)["litres"] == 32.5
    assert tool("naklady_na_auto")["cars"][0]["costs"][0]["amount"] == 50
    api.post("/api/cars", json={"name": "Octavia"})
    assert "Zadaj auto" in tool("pridaj_naklad_na_auto", **cost)


def test_transactions_are_filtered_and_summed(tool, add_account):
    account = add_account()
    for day, amount, category in ((1, 10, "Dar"), (2, 20, "Dar"), (3, 40, "Zdravie")):
        tool(
            "pridaj_vydavok",
            suma=amount, ucet=account, kategoria=category, datum=f"2026-02-0{day}",
        )  # fmt: skip
    found = tool("zoznam_transakcii", kategoria="dar", limit=1)
    assert (found["count"], found["totals"]) == (2, {"vydavok": {"EUR": 30}})
    assert [item["amount"] for item in found["transactions"]] == [20]
    assert tool("zoznam_transakcii", od="2026-02-03")["count"] == 1
    assert tool("zoznam_kategorii")["used"][0] == {"category": "Dar", "count": 2}


def test_all_overviews_can_be_read(api, tool, add_account):
    account = add_account()
    plan = {"main_account_id": account, "monthly_income": 1000_00, "monthly_expenses": 500_00}
    assert api.put("/api/plan", json=plan).status_code == 200
    assert tool("prehlad")["total_eur"] == 100
    assert tool("historia", mesiace=1)["months"][0]["balances"] == {str(account): 100}
    assert tool("projekcia", mesiace=1)["plan"]["monthly_income"] == 1000
    assert tool("pravidelne_platby") == {"payments": []}
    assert tool("investicie")["portfolio"] is None


def test_app_that_is_off_is_reported(api, monkeypatch):
    def refuse(request):
        raise httpx.ConnectError("refused")

    async def run():
        transport = httpx.MockTransport(refuse)
        async with httpx.AsyncClient(transport=transport, base_url="http://localhost") as http:
            monkeypatch.setattr(server, "api", Api(http))
            async with Client(server.mcp) as client:
                return await client.call_tool("zoznam_uctov", {})

    assert "JanFinance nebeží" in api.portal.call(run).content[0].text


def test_import_shows_a_preview_first(api, import_rows, add_account):
    rows = row("2026-02-01", 1000, "Mzda"), row("2026-02-02", -20.5, "Obchod")
    account = add_account()
    preview = import_rows(account, *rows)
    assert (preview["saved"], numbers(preview, "new")) == (False, [1, 2])
    assert preview["balance_check"]["difference"] == 0
    assert api.get("/api/transactions").json() == []

    assert import_rows(account, *rows, ulozit=True)["saved"]
    stored = {(t["type"], t["amount"], t["note"]) for t in api.get("/api/transactions").json()}
    assert stored == {("prijem", 1000_00, "Mzda"), ("vydavok", 20_50, "Obchod")}


def test_repeated_import_writes_nothing(api, import_rows, add_account):
    account = add_account()
    # Two equal payments on one day are both real.
    rows = row("2026-02-01", -5), row("2026-02-01", -5), row("2026-02-03", -5)
    import_rows(account, *rows, ulozit=True)
    again = import_rows(account, *rows, ulozit=True)
    assert (again["new"], numbers(again)) == ([], [1, 2, 3])
    assert again["balance_check"]["difference"] == 0
    assert len(api.get("/api/transactions").json()) == 3


def test_import_skips_what_was_recorded_by_hand(api, tool, import_rows, add_account):
    account = add_account()
    tool("pridaj_vydavok", suma=30, ucet=account, datum="2026-01-31")
    rows = row("2026-02-03", -30), row("2026-02-20", -30)
    assert numbers(import_rows(account, *rows)) == [1]
    result = import_rows(account, *rows, zapisat_aj=[1], ulozit=True)
    assert (numbers(result, "new"), result["skipped"]) == ([1, 2], [])
    assert len(api.get("/api/transactions").json()) == 3


def test_import_leaves_recurring_payments_to_the_app(api, import_rows, add_account):
    account = add_account()
    body = {"name": "Netflix", "amount": 9_99, "next_due": "2026-01-15", "account_id": account}
    api.post("/api/subscriptions", json=body)
    result = import_rows(account, row("2026-02-16", -9.99), row("2026-02-16", -8))
    assert numbers(result) == [1]
    assert "Netflix" in result["skipped"][0]["reason"]


def test_import_warns_about_recurring_payments_with_a_similar_amount(api, import_rows, add_account):
    account = add_account()
    body = {"name": "Netflix", "amount": 10_00, "next_due": "2026-02-15", "account_id": account}
    id = api.post("/api/subscriptions", json=body).json()["id"]
    rows = row("2026-02-17", -9.7), row("2026-02-17", -8), row("2026-02-17", 9.7)
    # First it waits for confirmation, then it is among the transactions.
    for _ in range(2):
        result = import_rows(account, *rows)
        assert [("Netflix" in item.get("warning", "")) for item in result["new"]] == [
            True,
            False,
            False,
        ]
        api.post(f"/api/subscriptions/{id}/pay", json={"due": "2026-02-15"})
    # A payment found with its exact amount is not offered again.
    result = import_rows(account, row("2026-02-15", -10), row("2026-02-17", -9.7))
    assert (numbers(result), "warning" in result["new"][0]) == ([1], False)


def test_import_has_to_match_the_statement(api, import_rows, add_account):
    account = add_account()
    item = row("2026-02-01", -5)
    assert "rozdiel je 1" in import_rows(account, item, konecny_zostatok=96)
    assert "v mene EUR" in import_rows(account, item, mena="CZK")
    assert "neexistuje" in import_rows(99, item)
    assert "nie sú" in import_rows(account, item, zapisat_aj=[2])
    assert "nemôže byť 0" in import_rows(account, row("2026-02-01", 0))
    assert api.get("/api/transactions").json() == []


def test_import_skips_days_before_the_account(import_rows, add_account):
    account = add_account(opened_on="2026-02-01")
    rows = row("2026-01-31", -5), row("2026-02-01", -5)
    assert numbers(import_rows(account, *rows)) == [1]
    assert "zapísať sa nedajú" in import_rows(account, *rows, zapisat_aj=[1])


def test_import_of_transfers_from_both_statements(api, import_rows, add_account):
    main, savings = add_account(), add_account("Sporenie", "sporiaci")
    crowns = add_account("Koruny", currency="CZK")
    import_rows(
        main,
        row("2026-02-01", -10, protiucet=savings),
        row("2026-02-02", 4, protiucet=crowns, suma_protiuctu=100),
        ulozit=True,
    )
    balances = [account["balance"] for account in api.get("/api/accounts").json()]
    assert balances == [94_00, 110_00, 0]
    # The other side of the transfer is on the second statement.
    assert numbers(import_rows(savings, row("2026-02-02", 10, protiucet=main))) == [1]
    other = import_rows(crowns, row("2026-02-02", -100), mena="CZK")
    assert numbers(other) == [1]
    wrong = row("2026-02-01", -10, protiucet=crowns)
    assert "suma_protiuctu" in import_rows(main, wrong)


def test_reading_a_statement(tool, tmp_path):
    empty = tmp_path / "vypis.pdf"
    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    writer.write(empty)
    assert "naskenovaný" in tool("precitaj_vypis", cesta=str(empty))
    assert "len 1 strán" in tool("precitaj_vypis", cesta=str(empty), od_strany=2)

    writer.encrypt("tajne")
    locked = tmp_path / "heslo.pdf"
    writer.write(locked)
    assert "heslom" in tool("precitaj_vypis", cesta=str(locked))

    broken = tmp_path / "zly.pdf"
    broken.write_bytes(b"nic")
    assert "nedá prečítať" in tool("precitaj_vypis", cesta=str(broken))
    assert "nedá otvoriť" in tool("precitaj_vypis", cesta=str(tmp_path / "chyba.pdf"))
    assert "PDF" in tool("precitaj_vypis", cesta=str(tmp_path / "janfinance.db"))
