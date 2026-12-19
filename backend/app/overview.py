"""Overall summary in euros. CZK amounts are converted at today's rate."""

from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .accounts import AccountOut
from .accounts import to_out as account_out
from .db import get_session
from .goals import GoalOut, all_goals
from .models import TransactionType
from .rates import Converter, RateOut
from .repositories import AccountRepository, SubscriptionRepository, TransactionRepository
from .savings import InterestOut, month_end, pending_interest
from .subscriptions import SubscriptionOut
from .subscriptions import to_out as subscription_out

router = APIRouter(prefix="/api/overview", tags=["overview"])


class AccountOverview(AccountOut):
    balance_eur: int


class PendingInterest(InterestOut):
    account_id: int


class Overview(BaseModel):
    total_eur: int
    rate: RateOut | None = Field(description="Rate used, null if nothing is in CZK")
    accounts: list[AccountOverview]
    month_income_eur: int
    month_expenses_eur: int
    month_car_eur: int
    subscriptions_eur: int = Field(description="Monthly total of active subscriptions")
    due_subscriptions: list[SubscriptionOut] = Field(description="Payments waiting for confirmation")
    pending_interest: list[PendingInterest] = Field(description="Interest waiting for confirmation")
    goals: list[GoalOut]


@router.get("")
def get_overview(session: Annotated[Session, Depends(get_session)]) -> Overview:
    today = Date.today()
    converter = Converter(session)
    rows = AccountRepository(session).all()
    currencies = {row.id: row.currency for row in rows}

    accounts = []
    for row in rows:
        out = account_out(session, row, today)
        accounts.append(
            AccountOverview(
                **out.model_dump(), balance_eur=converter.to_eur(out.balance, row.currency)
            )
        )

    def month_total(type: TransactionType, *, car_only: bool = False) -> int:
        sums = TransactionRepository(session).totals(
            type, today.replace(day=1), month_end(today), car_only=car_only
        )
        return sum(converter.to_eur(amount, currencies[id]) for id, amount in sums.items())

    subscriptions = SubscriptionRepository(session).all(active_only=True)
    return Overview(
        total_eur=sum(account.balance_eur for account in accounts),
        accounts=accounts,
        month_income_eur=month_total(TransactionType.prijem),
        month_expenses_eur=month_total(TransactionType.vydavok),
        month_car_eur=month_total(TransactionType.vydavok, car_only=True),
        subscriptions_eur=sum(
            converter.to_eur(row.amount, currencies[row.account_id]) for row in subscriptions
        ),
        due_subscriptions=[subscription_out(row) for row in subscriptions if row.next_due <= today],
        pending_interest=[
            PendingInterest(account_id=row.id, **interest.model_dump())
            for row in rows
            for interest in pending_interest(session, row, today)
        ],
        goals=all_goals(session),
        rate=RateOut.model_validate(converter.rate) if converter.rate else None,
    )
