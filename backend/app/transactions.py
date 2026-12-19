from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from .db import found, get_session
from .models import Transaction, TransactionType
from .repositories import AccountRepository, TransactionRepository

router = APIRouter(prefix="/api/transactions", tags=["transactions"])
Db = Annotated[Session, Depends(get_session)]


class TransactionIn(BaseModel):
    date: Date
    type: TransactionType
    amount: int = Field(gt=0, description="Always positive, type gives the direction")
    account_id: int
    to_account_id: int | None = None
    to_amount: int | None = Field(
        None, gt=0, description="Credited amount, only for transfers between currencies"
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
    accounts = AccountRepository(session)
    currencies = set()
    for account_id in filter(None, (body.account_id, body.to_account_id)):
        account = found(accounts.get(account_id), "Účet neexistuje.")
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
    return TransactionRepository(session).add(Transaction(**body.model_dump()))


@router.get("")
def list_transactions(
    session: Db,
    account_id: int | None = None,
    since: Date | None = None,
    until: Date | None = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[TransactionOut]:
    rows = TransactionRepository(session).search(
        account_id=account_id, since=since, until=until, limit=limit, offset=offset
    )
    return [TransactionOut.model_validate(row) for row in rows]


@router.post("", status_code=201)
def create_transaction(body: TransactionIn, session: Db) -> TransactionOut:
    transaction = add_transaction(session, body)
    session.commit()
    return TransactionOut.model_validate(transaction)


@router.put("/{id}")
def update_transaction(id: int, body: TransactionIn, session: Db) -> TransactionOut:
    transaction = found(TransactionRepository(session).get(id), "Transakcia neexistuje.")
    if body.type != transaction.type:
        # A car cost or a subscription may be linked to the expense.
        raise HTTPException(422, "Typ transakcie sa nedá zmeniť, zmaž ju a vytvor novú.")
    check_accounts(session, body)
    for name, value in body.model_dump().items():
        setattr(transaction, name, value)
    session.commit()
    return TransactionOut.model_validate(transaction)


@router.delete("/{id}", status_code=204)
def delete_transaction(id: int, session: Db) -> None:
    transactions = TransactionRepository(session)
    transactions.delete(found(transactions.get(id), "Transakcia neexistuje."))
    session.commit()
