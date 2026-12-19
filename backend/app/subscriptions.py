from calendar import monthrange
from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import ForeignKey, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from .accounts import Account
from .db import Base, get_or_404, get_session
from .transactions import TransactionIn, TransactionOut, TransactionType, add_transaction

router = APIRouter(prefix="/api/subscriptions", tags=["predplatné"])
Db = Annotated[Session, Depends(get_session)]


class Subscription(Base):
    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    amount: Mapped[int]
    next_due: Mapped[Date]
    due_day: Mapped[int]
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    category: Mapped[str]
    active: Mapped[bool]


class SubscriptionPayment(Base):
    """Väzba platby na predplatné. Jeden termín sa dá zaplatiť len raz."""

    __tablename__ = "subscription_payments"
    __table_args__ = (UniqueConstraint("subscription_id", "due"),)

    transaction_id: Mapped[int] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), primary_key=True
    )
    subscription_id: Mapped[int] = mapped_column(ForeignKey("subscriptions.id", ondelete="CASCADE"))
    due: Mapped[Date]


def on_day(year: int, month: int, day: int) -> Date:
    return Date(year, month, min(day, monthrange(year, month)[1]))


def next_date(due: Date, due_day: int) -> Date:
    """Rovnaký deň o mesiac. Platba k 31. sa po februári vráti na 31."""
    return on_day(due.year + due.month // 12, due.month % 12 + 1, due_day)


class SubscriptionIn(BaseModel):
    name: str = Field(min_length=1)
    amount: int = Field(gt=0, description="Mesačná suma v mene účtu")
    next_due: Date
    due_day: int | None = Field(
        None, ge=1, le=31, description="Deň v mesiaci, predvolene deň z next_due"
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


class PaymentIn(BaseModel):
    date: Date | None = Field(None, description="Predvolene deň splatnosti")
    amount: int | None = Field(None, gt=0, description="Predvolene suma predplatného")


def to_out(row: Subscription) -> SubscriptionOut:
    fields = {name: getattr(row, name) for name in SubscriptionIn.model_fields}
    return SubscriptionOut(id=row.id, **fields)


@router.get("")
def list_subscriptions(session: Db) -> list[SubscriptionOut]:
    query = select(Subscription).order_by(Subscription.next_due, Subscription.id)
    return [to_out(row) for row in session.scalars(query)]


@router.post("", status_code=201)
def create_subscription(body: SubscriptionIn, session: Db) -> SubscriptionOut:
    get_or_404(session, Account, body.account_id, "Účet neexistuje.")
    row = Subscription(**body.model_dump())
    session.add(row)
    session.commit()
    return to_out(row)


@router.put("/{id}")
def update_subscription(id: int, body: SubscriptionIn, session: Db) -> SubscriptionOut:
    row = get_or_404(session, Subscription, id, "Predplatné neexistuje.")
    get_or_404(session, Account, body.account_id, "Účet neexistuje.")
    for name, value in body.model_dump().items():
        setattr(row, name, value)
    session.commit()
    return to_out(row)


@router.delete("/{id}", status_code=204)
def delete_subscription(id: int, session: Db) -> None:
    """Zaplatené platby ostávajú medzi transakciami."""
    session.delete(get_or_404(session, Subscription, id, "Predplatné neexistuje."))
    session.commit()


@router.post("/{id}/pay", status_code=201)
def pay(id: int, body: PaymentIn, session: Db) -> TransactionOut:
    """Zapíše platbu za najbližší termín a termín posunie."""
    row = get_or_404(session, Subscription, id, "Predplatné neexistuje.")
    if not row.active:
        raise HTTPException(409, "Predplatné nie je aktívne.")
    paid = select(SubscriptionPayment).filter_by(subscription_id=id, due=row.next_due)
    if session.scalar(paid) is not None:
        raise HTTPException(409, "Tento termín je už zaplatený.")
    transaction = add_transaction(
        session,
        TransactionIn(
            date=body.date or row.next_due,
            type=TransactionType.vydavok,
            amount=body.amount or row.amount,
            account_id=row.account_id,
            category=row.category,
            note=row.name,
        ),
    )
    session.add(
        SubscriptionPayment(transaction_id=transaction.id, subscription_id=id, due=row.next_due)
    )
    row.next_due = next_date(row.next_due, row.due_day)
    session.commit()
    return transaction
