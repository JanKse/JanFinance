from datetime import date as Date

from pydantic import BaseModel, Field, model_validator

from app.dates import on_day
from app.models import SubscriptionType
from app.schemas.limits import Day, Money


class SubscriptionIn(BaseModel):
    name: str = Field(min_length=1)
    type: SubscriptionType = SubscriptionType.vydavok
    amount: Money = Field(gt=0, description="Monthly amount in the account currency")
    next_due: Day
    due_day: int | None = Field(
        None, ge=1, le=31, description="Day of the month, defaults to the day of next_due"
    )
    account_id: int
    category: str = "Predplatné"
    active: bool = True

    @model_validator(mode="after")
    def check_due_day(self):
        if self.due_day is None:
            self.due_day = self.next_due.day
        elif self.next_due != on_day(self.next_due.year, self.next_due.month, self.due_day):
            raise ValueError("Deň splatnosti nesedí s najbližším termínom.")
        return self


class SubscriptionOut(SubscriptionIn):
    id: int
    next_due: Date


class PaymentIn(BaseModel):
    due: Date = Field(description="Due date being paid, it has to be the current next_due")
    date: Day | None = Field(None, description="Defaults to the due date")
    amount: Money | None = Field(None, gt=0, description="Defaults to the subscription amount")
