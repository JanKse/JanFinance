from datetime import date as Date

from pydantic import BaseModel, ConfigDict, Field

from app.models import IncomeMethod
from app.schemas.limits import Money


class PlanBody(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    main_account_id: int
    monthly_income: Money = Field(
        0, ge=0, description="Used only until a finished month with recorded income exists"
    )
    monthly_expenses: Money = Field(
        ge=0, description="Regular expenses without subscriptions and savings deposits"
    )
    income_method: IncomeMethod = IncomeMethod.priemer
    income_months: int = Field(6, ge=3, le=6, description="How many finished months to use")
    minimum_income: Money | None = Field(
        None, ge=0, description="Certain monthly income, turns on the pessimistic scenario"
    )


class IncomeMonth(BaseModel):
    month: Date
    amount: int


class IncomeEstimate(BaseModel):
    """Amounts are in the currency of the main account."""

    amount: int = Field(description="Monthly income used by the projection and goals")
    average: int | None = Field(description="Null without records, like median")
    median: int | None
    months: list[IncomeMonth] = Field(
        description="Recorded income without interest and transfers, oldest first. "
        "Empty if monthly_income from the plan is used"
    )


class PlanOut(PlanBody):
    income: IncomeEstimate


class ProjectionPoint(BaseModel):
    date: Date
    total_eur: int = Field(description="All accounts and investments")
    pessimistic_total_eur: int | None = Field(
        description="With the minimum income, null if it is not set"
    )
    investments_eur: int | None = Field(
        description="Today's value in every month, null without IBKR data"
    )
    balances: dict[int, int] = Field(description="Balances by account id, in the account currency")
