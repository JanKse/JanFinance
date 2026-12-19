from datetime import date as Date

from pydantic import BaseModel, Field


class HistoryPoint(BaseModel):
    month: Date = Field(description="First day of the month")
    date: Date = Field(description="Day of the balances: month end, today for the current month")
    total_eur: int = Field(description="All accounts and investments")
    balances: dict[int, int] = Field(
        description="By account id, in the account currency, without accounts opened later"
    )
    investments_eur: int | None = Field(description="Null before the first IBKR data")
    income_eur: int = Field(description="Without transfers")
    expenses_eur: int = Field(description="Without transfers, including the car")
    car_eur: int
