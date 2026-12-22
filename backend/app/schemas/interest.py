from datetime import date as Date

from pydantic import BaseModel, Field

from app.schemas.limits import Day, Money


class InterestIn(BaseModel):
    month: Day
    net: Money | None = Field(None, gt=0, description="Credited amount, defaults to the suggestion")


class InterestOut(BaseModel):
    month: Date = Field(description="First day of the month")
    gross: int
    tax: int
    net: int


class InterestMonth(BaseModel):
    """Amounts in the account currency."""

    month: Date
    deposit: int = Field(description="Planned deposit, or the part the income can cover")
    gross: int
    tax: int
    net: int
    balance: int = Field(description="Expected balance after the deposit and net interest")
