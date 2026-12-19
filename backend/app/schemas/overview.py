from pydantic import BaseModel, Field

from app.schemas.account import AccountOut
from app.schemas.goal import GoalOut
from app.schemas.interest import InterestOut
from app.schemas.rate import RateOut
from app.schemas.subscription import SubscriptionOut


class AccountOverview(AccountOut):
    balance_eur: int


class PendingInterest(InterestOut):
    account_id: int


class Overview(BaseModel):
    total_eur: int = Field(description="All accounts and investments")
    investments_eur: int | None = Field(description="Null until IBKR data is downloaded")
    rate: RateOut | None = Field(description="Rate used, null if no account is in CZK")
    accounts: list[AccountOverview]
    month_income_eur: int
    month_expenses_eur: int
    month_car_eur: int
    subscriptions_eur: int = Field(description="Monthly total of active recurring expenses")
    due_subscriptions: list[SubscriptionOut] = Field(
        description="Recurring payments to confirm, incoming and outgoing"
    )
    pending_interest: list[PendingInterest] = Field(description="Interest to confirm")
    goals: list[GoalOut]
