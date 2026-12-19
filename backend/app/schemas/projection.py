from datetime import date as Date

from pydantic import BaseModel, ConfigDict, Field


class PlanBody(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    main_account_id: int
    monthly_income: int = Field(ge=0)
    monthly_expenses: int = Field(
        ge=0, description="Regular expenses without subscriptions and savings deposits"
    )


class ProjectionPoint(BaseModel):
    date: Date
    total_eur: int
    balances: dict[int, int] = Field(description="Balances by account id, in the account currency")
