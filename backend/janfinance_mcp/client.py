"""Calls to the API of the running app. Amounts are whole cents there, here they are decimal."""

import os
from decimal import Decimal
from typing import Any

import httpx
from mcp.server.mcpserver.exceptions import ToolError

# The app in Docker. The address is numeric, Windows tries IPv6 first for localhost.
DEFAULT_URL = "http://127.0.0.1:8020"

# Response fields with amounts in cents. A test checks that no field of the API is missing.
MONEY = {
    "amount", "amount_base", "average", "balance", "balance_eur", "balances", "car_eur", "cash",
    "cash_eur", "cost", "deposit", "deposited", "expenses_eur", "gain", "gross", "income_eur",
    "investments_eur", "median", "minimum_income", "month_car_eur", "month_expenses_eur",
    "month_income_eur", "monthly_deposit", "monthly_expenses", "monthly_income", "net", "opening",
    "pessimistic_total_eur", "remaining", "saved", "start_total", "subscriptions_eur", "target",
    "tax", "to_amount", "total", "total_eur", "unrealized_pnl", "unrealized_pnl_eur", "value",
    "value_eur", "withdrawn",
}  # fmt: skip


def cents(amount: Decimal) -> int:
    return int(amount * 100)


def with_decimals(data: Any, money: bool = False) -> Any:
    """Converts all amounts in a response from cents."""
    if isinstance(data, dict):
        return {key: with_decimals(value, money or key in MONEY) for key, value in data.items()}
    if isinstance(data, list):
        return [with_decimals(item, money) for item in data]
    return data / 100 if money and data is not None else data


def error_text(response: httpx.Response) -> str:
    try:
        detail = response.json()["detail"]
    except (ValueError, KeyError, TypeError):
        return f"JanFinance vrátil chybu {response.status_code}."
    if isinstance(detail, list):
        return "; ".join(f"{item['loc'][-1]}: {item['msg']}" for item in detail)
    return str(detail)


class Api:
    def __init__(self, http: httpx.AsyncClient | None = None):
        self.http = http or httpx.AsyncClient(
            base_url=os.environ.get("JANFINANCE_URL") or DEFAULT_URL,
            timeout=30,
            trust_env=False,  # a system proxy must not see the data
        )

    async def get(self, path: str, **params: Any) -> Any:
        """Amounts stay in cents."""
        used = {name: value for name, value in params.items() if value is not None}
        return await self._send("GET", path, params=used)

    async def post(self, path: str, body: dict[str, Any]) -> Any:
        return await self._send("POST", path, json=body)

    async def _send(self, method: str, path: str, **options: Any) -> Any:
        try:
            response = await self.http.request(method, path, **options)
        except httpx.ConnectError as error:
            raise ToolError(
                f"JanFinance nebeží na {self.http.base_url}. Spusti Docker Desktop, "
                "aplikácia sa potom zapne sama."
            ) from error
        except httpx.TransportError as error:
            unsure = (
                " Nie je isté, či sa záznam uložil. Pred opakovaním to over cez zoznam_transakcii."
                if method == "POST"
                else ""
            )
            raise ToolError(f"JanFinance neodpovedal.{unsure}") from error
        if response.is_error:
            raise ToolError(error_text(response))
        return response.json()
