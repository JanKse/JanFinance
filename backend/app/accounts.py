from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import found, get_session
from .models import Account, AccountKind, Currency
from .repositories import AccountRepository

router = APIRouter(prefix="/api/accounts", tags=["accounts"])
Db = Annotated[Session, Depends(get_session)]


# Withholding tax on interest in %, default by currency. Can be changed per account.
DEFAULT_TAX = {Currency.EUR: 19.0, Currency.CZK: 15.0}


class AccountIn(BaseModel):
    name: str = Field(min_length=1)
    kind: AccountKind
    currency: Currency = Currency.EUR
    opening: int = Field(0, description="Balance in minor units as of opened_on")
    opened_on: date
    rate: float = Field(0, ge=0, le=100, description="Annual interest in %, savings account only")
    tax_rate: float | None = Field(
        None, ge=0, le=100, description="Tax on interest in %, default by currency"
    )
    monthly_deposit: int = Field(0, ge=0, description="Planned deposit, savings account only")

    @model_validator(mode="after")
    def check_savings(self):
        if self.tax_rate is None:
            self.tax_rate = DEFAULT_TAX[self.currency]
        if self.kind != AccountKind.sporiaci and (self.rate or self.monthly_deposit):
            raise ValueError("Úrok a mesačný vklad má len sporiaci účet.")
        return self


class AccountOut(AccountIn):
    id: int
    balance: int


def to_out(session: Session, account: Account, as_of: date | None = None) -> AccountOut:
    fields = {name: getattr(account, name) for name in AccountIn.model_fields}
    balance = AccountRepository(session).balance(account, as_of or date.today())
    return AccountOut(id=account.id, balance=balance, **fields)


@router.get("")
def list_accounts(session: Db, as_of: date | None = None) -> list[AccountOut]:
    return [to_out(session, account, as_of) for account in AccountRepository(session).all()]


@router.post("", status_code=201)
def create_account(body: AccountIn, session: Db) -> AccountOut:
    account = AccountRepository(session).add(Account(**body.model_dump()))
    session.commit()
    return to_out(session, account)


@router.put("/{id}")
def update_account(id: int, body: AccountIn, session: Db) -> AccountOut:
    accounts = AccountRepository(session)
    account = found(accounts.get(id), "Účet neexistuje.")
    if body.currency != account.currency:
        raise HTTPException(422, "Mena účtu sa nedá zmeniť, založ nový účet.")
    first = accounts.first_transaction_date(id)
    if first is not None and body.opened_on > first:
        raise HTTPException(422, "Účet má transakcie staršie ako nový dátum založenia.")
    for name, value in body.model_dump().items():
        setattr(account, name, value)
    session.commit()
    return to_out(session, account)


@router.delete("/{id}", status_code=204)
def delete_account(id: int, session: Db) -> None:
    accounts = AccountRepository(session)
    account = found(accounts.get(id), "Účet neexistuje.")
    accounts.delete(account)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(
            409, "Účet sa používa, najprv zmaž alebo presuň naviazané záznamy."
        ) from error
