import asyncio
from datetime import date, datetime, timedelta
from io import BytesIO
from urllib.error import URLError
from urllib.parse import parse_qs, urlsplit

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import FlexSettings
from app.dates import add_months
from app.models import PortfolioLot, PortfolioSync
from app.services import flex, investments
from app.services.investments import is_due, tax_free_on

STARTED = (
    b"<FlexStatementResponse><Status>Success</Status><ReferenceCode>77</ReferenceCode>"
    b"<Url>https://example.com/ignored</Url></FlexStatementResponse>"
)
VALUES = """
<EquitySummaryByReportDateInBase currency="USD" reportDate="20261217" cash="100" total="1000" />
<EquitySummaryByReportDateInBase currency="USD" reportDate="2026-12-18" cash="125.505"
  total="1,250.00" dividendAccruals="1" />
"""
POSITIONS = """
<OpenPosition symbol="VWCE" description="FTSE ALL-WORLD" assetCategory="STK" conid="1" isin="IE1"
  currency="EUR" fxRateToBase="1.25" position="1.5" markPrice="100" positionValue="150"
  costBasisMoney="120" fifoPnlUnrealized="30" levelOfDetail="LOT" />
<OpenPosition symbol="VWCE" description="FTSE ALL-WORLD" assetCategory="STK" conid="1" isin="IE1"
  currency="EUR" fxRateToBase="1.25" position="0.5" markPrice="100" positionValue="50"
  costBasisMoney="60" fifoPnlUnrealized="-10" levelOfDetail="LOT" />
<OpenPosition symbol="AAPL" assetCategory="STK" conid="2" isin="" currency="USD" fxRateToBase="1"
  position="2" markPrice="250.125" positionValue="500.25" levelOfDetail="SUMMARY" />
"""


def failed(code: int) -> bytes:
    return (
        f"<FlexStatementResponse><Status>Fail</Status><ErrorCode>{code}</ErrorCode>"
        "<ErrorMessage>x</ErrorMessage></FlexStatementResponse>"
    ).encode()


def statement(values=VALUES, positions=POSITIONS, cash="", period="") -> bytes:
    return (
        '<FlexQueryResponse queryName="x" type="AF"><FlexStatements count="1">'
        f'<FlexStatement accountId="U0" {period}>'
        f"<EquitySummaryInBase>{values}</EquitySummaryInBase>"
        f"<OpenPositions>{positions}</OpenPositions>{cash}</FlexStatement></FlexStatements>"
        "</FlexQueryResponse>"
    ).encode()


@pytest.fixture
def ibkr(monkeypatch):
    """Replaces the IBKR server with prepared responses and records the requests."""
    responses: list[bytes | Exception] = []
    requests: list[tuple[str, dict]] = []

    def urlopen(request, timeout):
        parts = urlsplit(request.full_url)
        requests.append((parts.path.rsplit("/", 1)[1], parse_qs(parts.query)))
        response = responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return BytesIO(response)

    monkeypatch.setenv("IBKR_FLEX_TOKEN", "secret-token")
    monkeypatch.setenv("IBKR_FLEX_QUERY_ID", "42")
    monkeypatch.setattr(flex, "urlopen", urlopen)
    monkeypatch.setattr(flex, "DELAYS", (0, 0))

    def prepare(*items):
        responses[:] = items
        requests.clear()
        return requests

    return prepare


LOTS = POSITIONS.replace("SUMMARY", "LOT")


def test_not_configured(api):
    assert api.get("/api/investments").json() == {
        "configured": False,
        "updated_at": None,
        "error": None,
        "portfolio": None,
    }
    assert api.post("/api/investments/refresh").status_code == 409
    assert api.get("/api/overview").json()["investments_eur"] is None


def test_download_and_overview(api, add_account, ibkr):
    add_account(opening=100_00)
    requests = ibkr(STARTED, failed(1019), statement(positions=LOTS))
    data = api.post("/api/investments/refresh").json()
    assert requests == [
        ("SendRequest", {"t": ["secret-token"], "q": ["42"], "v": ["3"]}),
        ("GetStatement", {"t": ["secret-token"], "q": ["77"], "v": ["3"]}),
        ("GetStatement", {"t": ["secret-token"], "q": ["77"], "v": ["3"]}),
    ]
    assert (data["configured"], data["error"]) == (True, None)
    assert data["updated_at"].endswith("Z")
    portfolio = data["portfolio"]
    positions = portfolio.pop("positions")
    assert portfolio == {
        "date": "2026-12-18",
        "currency": "USD",
        "total": 1250_00,
        "cash": 125_51,
        "total_eur": 1000_00,
        "cash_eur": 100_41,
        "rate": {"date": "2026-12-18", "currency": "USD", "per_eur": 1.25},
        "history": [
            {"date": "2026-12-17", "total": 1000_00},
            {"date": "2026-12-18", "total": 1250_00},
        ],
        "performance": None,
    }
    apple, etf = positions
    assert (apple["symbol"], apple["value"], apple["value_eur"]) == ("AAPL", 500_25, 400_20)
    assert (apple["isin"], apple["cost"], apple["unrealized_pnl_eur"]) == (None, None, None)
    # Two lots are one position.
    assert (etf["quantity"], etf["price"], etf["value"], etf["cost"]) == (2, 100, 200_00, 180_00)
    assert (etf["value_eur"], etf["unrealized_pnl"], etf["unrealized_pnl_eur"]) == (
        200_00,
        20_00,
        20_00,
    )
    overview = api.get("/api/overview").json()
    assert (overview["investments_eur"], overview["total_eur"]) == (1000_00, 1100_00)
    assert overview["rate"] is None

    # The projection starts from the same total and keeps the value of investments.
    main = overview["accounts"][0]["id"]
    plan = {"main_account_id": main, "monthly_income": 50_00, "monthly_expenses": 0}
    api.put("/api/plan", json={**plan, "minimum_income": 0})
    points = api.get("/api/projection", params={"months": 1}).json()
    assert [p["total_eur"] for p in points] == [1100_00, 1150_00]
    assert [p["pessimistic_total_eur"] for p in points] == [1100_00, 1100_00]
    assert [p["investments_eur"] for p in points] == [1000_00, 1000_00]


def test_summary_rows_replace_lots_and_old_positions(api, ibkr):
    ibkr(STARTED, statement(positions=LOTS))
    api.post("/api/investments/refresh")
    ibkr(STARTED, statement())
    portfolio = api.post("/api/investments/refresh").json()["portfolio"]
    assert [row["symbol"] for row in portfolio["positions"]] == ["AAPL"]
    assert len(portfolio["history"]) == 2


def test_failure_keeps_data_and_never_shows_the_token(api, ibkr):
    ibkr(STARTED, statement())
    api.post("/api/investments/refresh")
    cases = [
        ([failed(1012)], "vypršala"),
        ([failed(1015)], "nie je platný"),
        ([URLError("secret-token")], "nepodarilo"),
        ([b"<html>"], "nepodarilo"),
        ([STARTED, failed(1019), failed(1019)], "príliš dlho"),
        ([STARTED, statement(values="")], "Net Asset Value"),
        ([STARTED, statement(values=VALUES.replace('currency="USD"', ""))], "currency"),
        ([STARTED, statement(values=VALUES.replace("20261217", "17/12/2026"))], "reportDate"),
        ([STARTED, b"<FlexQueryResponse />"], "jeden účet"),
    ]
    for responses, message in cases:
        ibkr(*responses)
        response = api.post("/api/investments/refresh")
        assert response.status_code == 503
        assert message in response.json()["detail"]
        assert "secret-token" not in response.text
        data = api.get("/api/investments").json()
        assert data["error"] == response.json()["detail"]
        assert data["portfolio"]["total"] == 1250_00


def test_download_is_due_once_a_day():
    at = datetime(2026, 12, 19, 12)
    assert is_due(None, at)
    assert not is_due(PortfolioSync(succeeded_at=at - timedelta(hours=5)), at)
    assert is_due(PortfolioSync(succeeded_at=at - timedelta(hours=7)), at)
    failed_at = PortfolioSync(attempted_at=at)
    assert not is_due(failed_at, at + timedelta(hours=3))
    assert is_due(failed_at, at + timedelta(hours=4))


def test_log_has_no_token_or_amounts(api, ibkr, caplog):
    caplog.set_level("DEBUG", logger="app")
    ibkr(STARTED, failed(1019), statement())
    api.post("/api/investments/refresh")
    ibkr(URLError("secret-token"))
    api.post("/api/investments/refresh")
    assert "not ready yet (code 1019)" in caplog.text
    assert (
        "Investments downloaded: 1 position rows, 2 lots, no deposits, 2 days up to 2026-12-18"
        in caplog.text
    )
    assert "IBKR SendRequest failed: URLError" in caplog.text
    assert "secret-token" not in caplog.text
    assert "1250" not in caplog.text


def value(day: str, total: int) -> str:
    return (
        f'<EquitySummaryByReportDateInBase currency="EUR" reportDate="{day}" cash="0" '
        f'total="{total}" />'
    )


def deposit(day: str, amount: str, currency="EUR", rate="1", **extra) -> str:
    row = {
        "type": "Deposits/Withdrawals",
        "currency": currency,
        "fxRateToBase": rate,
        "reportDate": day,
        "dateTime": f"{day};120000",
        "amount": amount,
        "levelOfDetail": "DETAIL",
        **extra,
    }
    return f"<CashTransaction {' '.join(f'{k}="{v}"' for k, v in row.items())} />"


def cash(*rows: str) -> str:
    return f"<CashTransactions>{''.join(rows)}</CashTransactions>"


def test_return_without_deposits(api, ibkr):
    values = value("20261101", 1000) + value("20261106", 1600) + value("20261111", 1500)
    rows = cash(
        deposit("20261101", "700"),  # already in the first value
        deposit("20261106", "500", currency="USD", rate="0.8"),
        deposit("20261106", "500", currency="USD", rate="0.8", levelOfDetail="SUMMARY"),
        deposit("20261111", "-100"),
        deposit("20261107", "5", type="Dividends"),
    )
    ibkr(STARTED, statement(values, cash=rows))
    result = api.post("/api/investments/refresh").json()["portfolio"]["performance"]
    assert result == {
        "since": "2026-11-01",
        "start_total": 1000_00,
        "deposited": 400_00,
        "withdrawn": 100_00,
        # 1500 - 1000 - 400 + 100
        "gain": 200_00,
        # 400 EUR was there for a half of the period: 200 / (1000 + 200)
        "return_percent": 16.67,
        # 1200 / 1000 and then 1600 / 1600
        "time_weighted_percent": 20.0,
        "deposits": [
            {"date": "2026-11-06", "currency": "USD", "amount": 500_00, "amount_base": 400_00},
            {"date": "2026-11-11", "currency": "EUR", "amount": -100_00, "amount_base": -100_00},
        ],
    }

    # The next statement no longer contains the oldest days, they stay stored.
    values = value("20261107", 1600) + value("20261112", 1700)
    ibkr(STARTED, statement(values, cash=cash(deposit("20261111", "-100"))))
    result = api.post("/api/investments/refresh").json()["portfolio"]["performance"]
    assert (result["since"], len(result["deposits"]), result["gain"]) == ("2026-11-01", 2, 400_00)

    # Without the section new deposits would be missing, so there is no return.
    ibkr(STARTED, statement(values))
    assert api.post("/api/investments/refresh").json()["portfolio"]["performance"] is None


def test_deposit_on_the_edge_of_the_period_is_kept(api, ibkr):
    # The first value is from the day before the period, deposits are only from the period.
    first = value("20251103", 1000) + value("20251104", 1500) + value("20251105", 1500)
    paid = cash(deposit("20251104", "500"))
    ibkr(STARTED, statement(first, cash=paid, period='fromDate="20251104"'))
    api.post("/api/investments/refresh")

    later = value("20251104", 1500) + value("20251105", 1500) + value("20251106", 1500)
    ibkr(STARTED, statement(later, cash=cash(), period='fromDate="20251105"'))
    result = api.post("/api/investments/refresh").json()["portfolio"]["performance"]
    assert (result["deposited"], result["gain"], result["return_percent"]) == (500_00, 0, 0)


@pytest.mark.parametrize("period", ["", 'fromDate="20251108"', 'fromDate="20251110"'])
def test_deposit_before_the_first_value_is_stored_once(api, ibkr, period):
    paid = cash(deposit("20251108", "500"))  # Saturday
    first = value("20251107", 1000) + value("20251110", 1500) + value("20251111", 1500)
    ibkr(STARTED, statement(first, cash=paid, period='fromDate="20251107"'))
    api.post("/api/investments/refresh")
    later = value("20251110", 1500) + value("20251111", 1500)
    for _ in range(2):
        ibkr(STARTED, statement(later, cash=paid, period=period))
        result = api.post("/api/investments/refresh").json()["portfolio"]["performance"]
        assert (len(result["deposits"]), result["gain"]) == (1, 0)


def test_no_deposits_in_the_period(api, ibkr):
    values = value("20261101", 1000) + value("20261111", 1100)
    ibkr(STARTED, statement(values, cash=cash()))
    result = api.post("/api/investments/refresh").json()["portfolio"]["performance"]
    assert (result["deposited"], result["gain"], result["return_percent"]) == (0, 100_00, 10.0)
    assert result["time_weighted_percent"] == 10.0

    values = value("20261101", 0) + value("20261111", 0)
    ibkr(STARTED, statement(values, cash=cash()))
    result = api.post("/api/investments/refresh").json()["portfolio"]["performance"]
    assert (result["return_percent"], result["time_weighted_percent"]) == (None, None)

    # The account starts empty, the first deposit is not a return.
    values = value("20261101", 0) + value("20261105", 1000) + value("20261111", 1100)
    ibkr(STARTED, statement(values, cash=cash(deposit("20261103", "1000"))))
    result = api.post("/api/investments/refresh").json()["portfolio"]["performance"]
    assert (result["gain"], result["time_weighted_percent"]) == (100_00, 10.0)


def holding(level: str, quantity: str, opened="", symbol="VWCE", category="STK") -> str:
    row = {
        "symbol": symbol,
        "assetCategory": category,
        "conid": symbol,
        "currency": "USD",
        "fxRateToBase": "0.8",
        "position": quantity,
        "markPrice": "10",
        "positionValue": str(float(quantity) * 10),
        "openPrice": "8",
        "costBasisMoney": str(float(quantity) * 8),
        "fifoPnlUnrealized": str(float(quantity) * 2),
        "openDateTime": opened,
        "levelOfDetail": level,
    }
    return f"<OpenPosition {' '.join(f'{k}="{v}"' for k, v in row.items())} />"


def test_lots_and_time_test(api, ibkr):
    today = date.today()
    passed = add_months(today, -12) - timedelta(days=1)
    recent = today - timedelta(days=10)
    rows = (
        holding("SUMMARY", "5.5")
        + holding("LOT", "1.5", f"{recent:%Y%m%d};153000")
        + holding("LOT", "4", f"{passed:%Y-%m-%d}, 15:30:00")
        + holding("SUMMARY", "-2", symbol="C100", category="OPT")
        + holding("LOT", "-2", f"{passed:%Y%m%d}", symbol="C100", category="OPT")
        + holding("SUMMARY", "-1", symbol="SHORT")
        + holding("LOT", "-1", f"{passed:%Y%m%d}", symbol="SHORT")
    )
    ibkr(STARTED, statement(value("20261218", 1000), rows))
    option, short, etf = api.post("/api/investments/refresh").json()["portfolio"]["positions"]
    assert (etf["quantity"], etf["tax_free_quantity"]) == (5.5, 4)
    free_on = add_months(recent, 12) + timedelta(days=1)
    assert etf["lots"] == [
        {
            "acquired_on": passed.isoformat(),
            "quantity": 4,
            "open_price": 8,
            "value": 40_00,
            "value_eur": 32_00,
            "cost": 32_00,
            "unrealized_pnl": 8_00,
            "unrealized_pnl_eur": 6_40,
            "tax_free_on": (add_months(passed, 12) + timedelta(days=1)).isoformat(),
            "days_left": 0,
        },
        {
            "acquired_on": recent.isoformat(),
            "quantity": 1.5,
            "open_price": 8,
            "value": 15_00,
            "value_eur": 12_00,
            "cost": 12_00,
            "unrealized_pnl": 3_00,
            "unrealized_pnl_eur": 2_40,
            "tax_free_on": free_on.isoformat(),
            "days_left": (free_on - today).days,
        },
    ]
    for row in (option, short):
        assert (row["tax_free_quantity"], len(row["lots"])) == (None, 1)
        assert (row["lots"][0]["tax_free_on"], row["lots"][0]["days_left"]) == (None, None)

    # A statement with summaries only replaces them, nothing old stays.
    ibkr(STARTED, statement(value("20261218", 1000), holding("SUMMARY", "5.5")))
    (etf,) = api.post("/api/investments/refresh").json()["portfolio"]["positions"]
    assert (etf["lots"], etf["tax_free_quantity"]) == ([], None)


def test_time_test_needs_more_than_a_year():
    lot = PortfolioLot(opened_on=date(2025, 3, 10), quantity=1)
    assert tax_free_on(lot, "STK") == date(2026, 3, 11)
    lot = PortfolioLot(opened_on=date(2024, 2, 29), quantity=1)
    assert tax_free_on(lot, "STK") == date(2025, 3, 1)


def refresh(api):
    return api.post("/api/investments/refresh")


def test_return_of_an_account_that_starts_empty(api, ibkr):
    values = value("20251218", 0) + value("20261208", 1000) + value("20261218", 1020)
    ibkr(STARTED, statement(values, cash=cash(deposit("20261208", "1000"))))
    result = refresh(api).json()["portfolio"]["performance"]
    assert (result["return_percent"], result["time_weighted_percent"]) == (2.0, 2.0)


def test_missing_fields_are_reported(api, ibkr):
    paid = deposit("20261218", "5")
    for section, field in (
        ({"cash": cash(paid.replace('type="Deposits/Withdrawals"', ""))}, "Type"),
        ({"cash": cash(paid.replace('levelOfDetail="DETAIL"', ""))}, "levelOfDetail"),
        ({"positions": POSITIONS.replace('levelOfDetail="LOT"', "")}, "levelOfDetail"),
    ):
        ibkr(STARTED, statement(**section))
        assert field in refresh(api).json()["detail"]


def test_temporary_errors_are_retried(api, ibkr):
    requests = ibkr(failed(1018), STARTED, statement())
    assert refresh(api).status_code == 200
    assert [method for method, _ in requests] == ["SendRequest", "SendRequest", "GetStatement"]
    ibkr(STARTED, URLError("x"), statement())
    assert refresh(api).status_code == 200
    ibkr(STARTED, URLError("x"), URLError("x"))
    assert refresh(api).status_code == 503


def test_unexpected_failure_is_shown_and_keeps_data(api, ibkr, monkeypatch):
    ibkr(STARTED, statement())
    refresh(api)

    async def broken(*_):
        raise RuntimeError("1250")

    monkeypatch.setattr(investments, "save_statement", broken)
    ibkr(STARTED, statement())
    assert refresh(api).status_code == 503
    data = api.get("/api/investments").json()
    assert "nepodarilo uložiť" in data["error"]
    assert data["portfolio"]["total"] == 1250_00


def test_stopped_download_is_due_again(api, ibkr, monkeypatch):
    async def stopped(*_):
        raise asyncio.CancelledError

    monkeypatch.setattr(flex, "download", stopped)

    async def run():
        async with AsyncSession(api.app.state.engine, expire_on_commit=False) as session:
            with pytest.raises(asyncio.CancelledError):
                await investments.sync(session)
        async with AsyncSession(api.app.state.engine) as session:
            return is_due(await session.get(PortfolioSync, 1), investments.now())

    ibkr()
    assert api.portal.call(run)


def test_long_break_starts_the_return_again(api, ibkr):
    ibkr(STARTED, statement(value("20250103", 1000) + value("20250106", 1000), cash=cash()))
    refresh(api)
    ibkr(STARTED, statement(value("20260601", 6000) + value("20260602", 6000), cash=cash()))
    result = refresh(api).json()["portfolio"]["performance"]
    assert (result["since"], result["gain"]) == ("2026-06-01", 0)


def test_unreadable_settings_are_reported(api, monkeypatch, tmp_path):
    (tmp_path / ".env").write_text("IBKR_FLEX_TOKEN=x", encoding="utf-16")
    monkeypatch.setitem(FlexSettings.model_config, "env_file", tmp_path / ".env")
    data = api.get("/api/investments").json()
    assert (data["configured"], "UTF-8" in data["error"]) == (False, True)
