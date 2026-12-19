from datetime import date as Date
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import CheckConstraint, ForeignKey, or_, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from .db import Base, get_or_404, get_session

router = APIRouter(prefix="/api/transactions", tags=["transactions"])
Db = Annotated[Session, Depends(get_session)]


class TransactionType(StrEnum):
    prijem = "prijem"
    vydavok = "vydavok"
    prevod = "prevod"


class Transaction(Base):
    __tablename__ = "transactions"
    __table_args__ = (CheckConstraint("amount > 0"), CheckConstraint("to_amount > 0"))

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[Date] = mapped_column(index=True)
    type: Mapped[TransactionType]
    amount: Mapped[int]
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    to_account_id: Mapped[int | None] = mapped_column(ForeignKey("accounts.id"), index=True)
    to_amount: Mapped[int | None]
    category: Mapped[str]
    note: Mapped[str]


class TransactionIn(BaseModel):
    date: Date
    type: TransactionType
    amount: int = Field(gt=0, description="Always positive, in minor units, type gives the direction")
    account_id: int
    to_account_id: int | None = None
    to_amount: int | None = Field(
        None, gt=0, description="Credited amount in the target currency, only for transfers between currencies"
    )
    category: str = ""
    note: str = ""

    @model_validator(mode="after")
    def check_target(self):
        if self.type == TransactionType.prevod:
            if self.to_account_id is None or self.to_account_id == self.account_id:
                raise ValueError("Prevod potrebuje iný cieľový účet.")
        elif self.to_account_id is not None or self.to_amount is not None:
            raise ValueError("Cieľový účet má len prevod.")
        return self


class TransactionOut(TransactionIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


def check_accounts(session: Session, body: TransactionIn) -> None:
    from .accounts import Account

    currencies = set()
    for account_id in filter(None, (body.account_id, body.to_account_id)):
        account = get_or_404(session, Account, account_id, "Účet neexistuje.")
        if body.date < account.opened_on:
            raise HTTPException(422, f"Dátum je pred založením účtu {account.name}.")
        currencies.add(account.currency)
    if len(currencies) == 2 and body.to_amount is None:
        raise HTTPException(422, "Prevod medzi menami potrebuje aj pripísanú sumu.")
    if len(currencies) == 1 and body.to_amount is not None:
        raise HTTPException(422, "Pripísanú sumu má len prevod medzi menami.")


def add_transaction(session: Session, body: TransactionIn) -> Transaction:
    """Adds a transaction without committing, so the caller can save it with its link."""
    check_accounts(session, body)
    transaction = Transaction(**body.model_dump())
    session.add(transaction)
    session.flush()
    return transaction


@router.get("")
def list_transactions(
    session: Db,
    account_id: int | None = None,
    since: Date | None = None,
    until: Date | None = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[TransactionOut]:
    query = select(Transaction).order_by(Transaction.date.desc(), Transaction.id.desc())
    if account_id is not None:
        query = query.where(
            or_(Transaction.account_id == account_id, Transaction.to_account_id == account_id)
        )
    if since is not None:
        query = query.where(Transaction.date >= since)
    if until is not None:
        query = query.where(Transaction.date <= until)
    return list(session.scalars(query.limit(limit).offset(offset)))


@router.post("", status_code=201)
def create_transaction(body: TransactionIn, session: Db) -> TransactionOut:
    transaction = add_transaction(session, body)
    session.commit()
    return transaction


@router.put("/{id}")
def update_transaction(id: int, body: TransactionIn, session: Db) -> TransactionOut:
    transaction = get_or_404(session, Transaction, id, "Transakcia neexistuje.")
    if body.type != transaction.type:
        # A car cost or a subscription may be linked to the expense.
        raise HTTPException(422, "Typ transakcie sa nedá zmeniť, zmaž ju a vytvor novú.")
    check_accounts(session, body)
    for name, value in body.model_dump().items():
        setattr(transaction, name, value)
    session.commit()
    return transaction


@router.delete("/{id}", status_code=204)
def delete_transaction(id: int, session: Db) -> None:
    session.delete(get_or_404(session, Transaction, id, "Transakcia neexistuje."))
    session.commit()
