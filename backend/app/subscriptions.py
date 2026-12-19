from calendar import monthrange
from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.orm import Session

from .db import found, get_session
from .models import Subscription, SubscriptionPayment, TransactionType
from .repositories import (
    AccountRepository,
    SubscriptionPaymentRepository,
    SubscriptionRepository,
)
from .transactions import TransactionIn, TransactionOut, add_transaction

router = APIRouter(prefix="/api/subscriptions", tags=["subscriptions"])
Db = Annotated[Session, Depends(get_session)]


def on_day(year: int, month: int, day: int) -> Date:
    return Date(year, month, min(day, monthrange(year, month)[1]))


def next_date(due: Date, due_day: int) -> Date:
    """Same day next month. A payment due on the 31st returns to it after February."""
    return on_day(due.year + due.month // 12, due.month % 12 + 1, due_day)


class SubscriptionIn(BaseModel):
    name: str = Field(min_length=1)
    amount: int = Field(gt=0, description="Monthly amount in the account currency")
    next_due: Date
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


class PaymentIn(BaseModel):
    date: Date | None = Field(None, description="Defaults to the due date")
    amount: int | None = Field(None, gt=0, description="Defaults to the subscription amount")


def to_out(row: Subscription) -> SubscriptionOut:
    fields = {name: getattr(row, name) for name in SubscriptionIn.model_fields}
    return SubscriptionOut(id=row.id, **fields)


@router.get("")
def list_subscriptions(session: Db) -> list[SubscriptionOut]:
    return [to_out(row) for row in SubscriptionRepository(session).all()]


@router.post("", status_code=201)
def create_subscription(body: SubscriptionIn, session: Db) -> SubscriptionOut:
    found(AccountRepository(session).get(body.account_id), "Účet neexistuje.")
    row = SubscriptionRepository(session).add(Subscription(**body.model_dump()))
    session.commit()
    return to_out(row)


@router.put("/{id}")
def update_subscription(id: int, body: SubscriptionIn, session: Db) -> SubscriptionOut:
    row = found(SubscriptionRepository(session).get(id), "Predplatné neexistuje.")
    found(AccountRepository(session).get(body.account_id), "Účet neexistuje.")
    for name, value in body.model_dump().items():
        setattr(row, name, value)
    session.commit()
    return to_out(row)


@router.delete("/{id}", status_code=204)
def delete_subscription(id: int, session: Db) -> None:
    """Recorded payments stay among the transactions."""
    subscriptions = SubscriptionRepository(session)
    subscriptions.delete(found(subscriptions.get(id), "Predplatné neexistuje."))
    session.commit()


@router.post("/{id}/pay", status_code=201)
def pay(id: int, body: PaymentIn, session: Db) -> TransactionOut:
    """Records the payment for the next due date and moves the date forward."""
    row = found(SubscriptionRepository(session).get(id), "Predplatné neexistuje.")
    if not row.active:
        raise HTTPException(409, "Predplatné nie je aktívne.")
    payments = SubscriptionPaymentRepository(session)
    if payments.is_paid(id, row.next_due):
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
    payments.add(
        SubscriptionPayment(transaction_id=transaction.id, subscription_id=id, due=row.next_due)
    )
    row.next_due = next_date(row.next_due, row.due_day)
    session.commit()
    return TransactionOut.model_validate(transaction)
