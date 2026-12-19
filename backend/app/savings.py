"""Interest: calculated daily from the closing balance, credited monthly after tax.

The app only suggests it. It is recorded once confirmed, with a corrected amount if needed.
"""

from calendar import monthrange
from collections import defaultdict
from datetime import date as Date
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import ForeignKey, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from .accounts import Account, AccountKind, account_transactions
from .db import Base, get_or_404, get_session
from .transactions import (
    Transaction,
    TransactionIn,
    TransactionOut,
    TransactionType,
    add_transaction,
)

router = APIRouter(prefix="/api/accounts/{id}/interest", tags=["interest"])
Db = Annotated[Session, Depends(get_session)]


class InterestPosting(Base):
    """Links credited interest to its month. A month can be credited only once."""

    __tablename__ = "interest_postings"
    __table_args__ = (UniqueConstraint("account_id", "month"),)

    transaction_id: Mapped[int] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), primary_key=True
    )
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    month: Mapped[Date]


class InterestOut(BaseModel):
    month: Date = Field(description="First day of the month")
    gross: int
    tax: int
    net: int


class InterestIn(BaseModel):
    month: Date
    net: int | None = Field(None, gt=0, description="Amount actually credited, defaults to the suggestion")


def cents(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), ROUND_HALF_UP))


def after_tax(gross: Decimal, tax_rate: float) -> tuple[int, int, int]:
    """Gross interest, tax and net interest in whole minor units."""
    total = cents(gross)
    tax = cents(total * Decimal(str(tax_rate)) / 100)
    return total, tax, total - tax


def month_end(day: Date) -> Date:
    return day.replace(day=monthrange(day.year, day.month)[1])


def daily_changes(session: Session, account_id: int) -> dict[Date, int]:
    changes: dict[Date, int] = defaultdict(int)
    for t in session.scalars(select(Transaction).where(account_transactions(account_id))):
        if t.to_account_id == account_id:
            changes[t.date] += t.to_amount or t.amount
        else:
            changes[t.date] += t.amount if t.type == TransactionType.prijem else -t.amount
    return changes


def pending_interest(session: Session, account: Account, today: Date) -> list[InterestOut]:
    """Suggestions for finished months not credited yet, oldest first."""
    if account.kind != AccountKind.sporiaci or account.rate == 0:
        return []
    posted = set(session.scalars(select(InterestPosting.month).filter_by(account_id=account.id)))
    changes = daily_changes(session, account.id)
    daily_rate = Decimal(str(account.rate)) / 100 / 365
    result = []
    balance, day = account.opening, account.opened_on
    while (end := month_end(day)) < today:
        month, total = day.replace(day=1), 0
        while day <= end:
            balance += changes.get(day, 0)
            total += max(balance, 0)
            day += timedelta(days=1)
        if month in posted:
            continue
        gross, tax, net = after_tax(total * daily_rate, account.tax_rate)
        if net > 0:
            result.append(InterestOut(month=month, gross=gross, tax=tax, net=net))
            balance += net  # the next month earns interest on this suggestion too
    return result


def savings_step(balance: int, account: Account) -> int:
    """Balance a month later: average monthly interest after tax plus the planned deposit."""
    gross = max(balance, 0) * Decimal(str(account.rate)) / 100 / 12
    return balance + after_tax(gross, account.tax_rate)[2] + account.monthly_deposit


@router.get("")
def list_pending(id: int, session: Db) -> list[InterestOut]:
    account = get_or_404(session, Account, id, "Účet neexistuje.")
    return pending_interest(session, account, Date.today())


@router.post("", status_code=201)
def post_interest(id: int, body: InterestIn, session: Db) -> TransactionOut:
    account = get_or_404(session, Account, id, "Účet neexistuje.")
    month = body.month.replace(day=1)
    pending = {row.month: row for row in pending_interest(session, account, Date.today())}
    if month not in pending:
        raise HTTPException(409, "Za tento mesiac nie je čo pripísať.")
    transaction = add_transaction(
        session,
        TransactionIn(
            date=month_end(month),
            type=TransactionType.prijem,
            amount=body.net or pending[month].net,
            account_id=id,
            category="Úrok",
            note=f"Úrok {month:%m/%Y}",
        ),
    )
    session.add(InterestPosting(transaction_id=transaction.id, account_id=id, month=month))
    session.commit()
    return transaction
