"""Parts of an IBKR Flex statement the app uses. Names are the XML attributes."""

from datetime import date as Date
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, BeforeValidator, Field


def parse_date(value: object) -> object:
    # Pydantic would read yyyyMMdd as a timestamp.
    return Date.fromisoformat(value) if isinstance(value, str) else value


def parse_number(value: object) -> object:
    return value.replace(",", "") if isinstance(value, str) else value


def parse_day(value: object) -> object:
    """The day of a date with time, e.g. 20260131;093000 or 2026-01-31 09:30:00."""
    if not isinstance(value, str):
        return value
    digits = value.replace("-", "")[:8]
    return Date.fromisoformat(digits)


FlexDate = Annotated[Date, BeforeValidator(parse_date)]
Number = Annotated[Decimal, BeforeValidator(parse_number)]
FlexDay = Annotated[Date, BeforeValidator(parse_day)]
CurrencyCode = Annotated[str, Field(pattern="^[A-Z]{3}$")]


class FlexValue(BaseModel):
    """Net asset value in the base currency at the end of a day."""

    currency: CurrencyCode
    reportDate: FlexDate
    cash: Number
    total: Number


class FlexPosition(BaseModel):
    symbol: str
    description: str = ""
    assetCategory: str = ""
    conid: str | None = None
    isin: str | None = None
    currency: CurrencyCode
    fxRateToBase: Number
    position: Number
    markPrice: Number
    positionValue: Number
    costBasisMoney: Number | None = None
    fifoPnlUnrealized: Number | None = None
    openPrice: Number | None = None
    openDateTime: FlexDay | None = None
    # Without it a statement with both levels would count everything twice.
    levelOfDetail: str


class FlexCash(BaseModel):
    """A deposit, or a withdrawal with a negative amount."""

    currency: CurrencyCode
    fxRateToBase: Number
    reportDate: FlexDate
    amount: Number
    levelOfDetail: str


class FlexPeriod(BaseModel):
    """Attributes of the statement itself."""

    fromDate: FlexDate | None = None


class FlexStatement(BaseModel):
    from_date: Date | None = Field(description="First day of the period, with its deposits")
    values: list[FlexValue]
    positions: list[FlexPosition]
    lots: list[FlexPosition] = Field(description="Empty if the query has only the summary level")
    deposits: list[FlexCash] | None = Field(description="None if the query does not contain them")
