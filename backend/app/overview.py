"""Overall summary in euros. CZK amounts are converted at today's rate."""

from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .accounts import Account, AccountOut
from .accounts import to_out as account_out
from .cars import CarCost
from .db import get_session
from .goals import GoalOut, all_goals
from .rates import Converter, RateOut
from .savings import InterestOut, month_end, pending_interest
from .subscriptions import Subscription, SubscriptionOut
from .subscriptions import to_out as subscription_out
from .transactions import Transaction, TransactionType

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
    rows = list(session.scalars(select(Account).order_by(Account.id)))
    currencies = {row.id: row.currency for row in rows}

    accounts = []
    for row in rows:
        out = account_out(session, row, today)
        accounts.append(
            AccountOverview(
                **out.model_dump(), balance_eur=converter.to_eur(out.balance, row.currency)
            )
        )

    def month_total(query) -> int:
        query = query.where(Transaction.date.between(today.replace(day=1), month_end(today)))
        sums = session.execute(query.group_by(Transaction.account_id))
        return sum(converter.to_eur(amount, currencies[id]) for id, amount in sums)

    amounts = select(Transaction.account_id, func.sum(Transaction.amount))
    subscriptions = list(
        session.scalars(select(Subscription).filter_by(active=True).order_by(Subscription.next_due))
    )
    return Overview(
        total_eur=sum(account.balance_eur for account in accounts),
        accounts=accounts,
        month_income_eur=month_total(amounts.where(Transaction.type == TransactionType.prijem)),
        month_expenses_eur=month_total(amounts.where(Transaction.type == TransactionType.vydavok)),
        month_car_eur=month_total(amounts.join(CarCost, CarCost.transaction_id == Transaction.id)),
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
