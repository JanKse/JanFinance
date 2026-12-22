from datetime import date as Date

from pydantic import BaseModel, Field

from app.models import Currency
from app.schemas.limits import Day, Money


class GoalIn(BaseModel):
    name: str = Field(min_length=1)
    target: Money = Field(gt=0)
    deadline: Day | None = None
    account_id: int


class GoalOut(GoalIn):
    id: int
    deadline: Date | None
    currency: Currency
    saved: int
    remaining: int
    percent: float
    reached_on: Date | None = Field(description="Estimated completion, null if not within 50 years")
    pessimistic_reached_on: Date | None = Field(
        description="The same with the minimum income from the plan, null also if it is not set"
    )
    on_track: bool | None = Field(description="Whether the deadline will be met, null without one")
