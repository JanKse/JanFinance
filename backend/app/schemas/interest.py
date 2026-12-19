from datetime import date as Date

from pydantic import BaseModel, Field


class InterestIn(BaseModel):
    month: Date
    net: int | None = Field(None, gt=0, description="Credited amount, defaults to the suggestion")


class InterestOut(BaseModel):
    month: Date = Field(description="First day of the month")
    gross: int
    tax: int
    net: int


class InterestMonth(BaseModel):
    """Amounts in the account currency."""

    month: Date
    deposit: int
    gross: int
    tax: int
    net: int
    balance: int = Field(description="Expected balance after the deposit and net interest")
