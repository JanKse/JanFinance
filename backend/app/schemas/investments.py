from datetime import date as Date
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CurrencyRate(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    date: Date
    currency: str
    per_eur: float


class LotOut(BaseModel):
    acquired_on: Date | None = Field(description="Trade date")
    quantity: float
    open_price: float | None = Field(description="Purchase price of one unit, in whole units")
    value: int
    value_eur: int
    cost: int | None
    unrealized_pnl: int | None
    unrealized_pnl_eur: int | None
    tax_free_on: Date | None = Field(
        description="First day when a sale passes the Slovak one year time test. "
        "Null if the test does not apply (options, short positions) or the date is unknown"
    )
    days_left: int | None = Field(description="Days to tax_free_on, 0 when it has passed")


class PositionOut(BaseModel):
    symbol: str
    description: str
    category: str = Field(description="IBKR asset class, e.g. STK, OPT, BOND, FUND")
    isin: str | None
    currency: str
    quantity: float = Field(description="Can be fractional, negative for short positions")
    price: float = Field(description="Closing price of one unit, in whole currency units")
    value: int
    value_eur: int
    cost: int | None
    unrealized_pnl: int | None
    unrealized_pnl_eur: int | None
    tax_free_quantity: float | None = Field(
        description="How much has passed the time test, null if it does not apply or is unknown"
    )
    lots: list[LotOut] = Field(
        description="Oldest first, empty if the Flex Query does not contain them"
    )


class PortfolioPoint(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    date: Date
    total: int


class DepositOut(BaseModel):
    """Negative amounts are withdrawals."""

    model_config = ConfigDict(from_attributes=True)
    date: Date
    currency: str
    amount: int
    amount_base: int = Field(description="In the base currency, at the rate of that day")


class Performance(BaseModel):
    """Development since the first known day, in the base currency."""

    since: Date
    start_total: int = Field(description="Value at the end of the first day")
    deposited: int
    withdrawn: int = Field(description="As a positive number")
    gain: int = Field(description="Change of the value without deposits and withdrawals")
    return_percent: float | None = Field(
        description="For the whole period, not per year. Every deposit counts from its day "
        "(modified Dietz method). Null if it cannot be calculated"
    )
    time_weighted_percent: float | None = Field(
        description="For the whole period, regardless of the size and timing of deposits. "
        "Comparable with an index. Null if it cannot be calculated"
    )
    deposits: list[DepositOut] = Field(description="Oldest first")


class Portfolio(BaseModel):
    date: Date = Field(description="Trading day the values are from, usually the previous one")
    currency: str = Field(description="Base currency of the IBKR account")
    total: int = Field(description="Includes cash and accruals")
    cash: int
    total_eur: int
    cash_eur: int
    rate: CurrencyRate | None = Field(description="Rate used, null if the base is EUR")
    positions: list[PositionOut]
    performance: Performance | None = Field(
        description="Null if the Flex Query does not contain deposits and withdrawals"
    )
    history: list[PortfolioPoint] = Field(description="Oldest first, in the base currency")


class Investments(BaseModel):
    configured: bool = Field(description="Whether the IBKR token and query id are set")
    updated_at: datetime | None = Field(description="Last successful download")
    error: str | None = Field(description="Why the last download failed, null if it succeeded")
    portfolio: Portfolio | None = Field(description="Null until the first successful download")
