from datetime import date
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from .db import Base, get_or_404, get_session
from .transactions import Transaction, TransactionType

router = APIRouter(prefix="/api/accounts", tags=["accounts"])
Db = Annotated[Session, Depends(get_session)]


class AccountKind(StrEnum):
    bezny = "bezny"
    hotovost = "hotovost"
    sporiaci = "sporiaci"


class Currency(StrEnum):
    EUR = "EUR"
    CZK = "CZK"


# Withholding tax on interest in %, default by currency. Can be changed per account.
DEFAULT_TAX = {Currency.EUR: 19.0, Currency.CZK: 15.0}


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    kind: Mapped[AccountKind]
    currency: Mapped[Currency]
    opening: Mapped[int]
    opened_on: Mapped[date]
    rate: Mapped[float]
    tax_rate: Mapped[float]
    monthly_deposit: Mapped[int]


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
    monthly_deposit: int = Field(0, ge=0, description="Planned monthly deposit, savings account only")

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


def account_transactions(account_id: int):
    return or_(Transaction.account_id == account_id, Transaction.to_account_id == account_id)


def balance(session: Session, account: Account, as_of: date) -> int:
    """Balance at the end of the as_of day."""
    incoming = or_(
        Transaction.to_account_id == account.id,
        Transaction.type == TransactionType.prijem,
    )
    signed = case(
        # A transfer between currencies credits a different amount than it debits.
        (incoming, func.coalesce(Transaction.to_amount, Transaction.amount)),
        else_=-Transaction.amount,
    )
    moved = session.scalar(
        select(func.coalesce(func.sum(signed), 0)).where(
            account_transactions(account.id), Transaction.date <= as_of
        )
    )
    return account.opening + moved


def to_out(session: Session, account: Account, as_of: date | None = None) -> AccountOut:
    fields = {name: getattr(account, name) for name in AccountIn.model_fields}
    return AccountOut(
        id=account.id, balance=balance(session, account, as_of or date.today()), **fields
    )


@router.get("")
def list_accounts(session: Db, as_of: date | None = None) -> list[AccountOut]:
    accounts = session.scalars(select(Account).order_by(Account.id))
    return [to_out(session, account, as_of) for account in accounts]


@router.post("", status_code=201)
def create_account(body: AccountIn, session: Db) -> AccountOut:
    account = Account(**body.model_dump())
    session.add(account)
    session.commit()
    return to_out(session, account)


@router.put("/{id}")
def update_account(id: int, body: AccountIn, session: Db) -> AccountOut:
    account = get_or_404(session, Account, id, "Účet neexistuje.")
    if body.currency != account.currency:
        raise HTTPException(422, "Mena účtu sa nedá zmeniť, založ nový účet.")
    first = session.scalar(select(func.min(Transaction.date)).where(account_transactions(id)))
    if first is not None and body.opened_on > first:
        raise HTTPException(422, "Účet má transakcie staršie ako nový dátum založenia.")
    for name, value in body.model_dump().items():
        setattr(account, name, value)
    session.commit()
    return to_out(session, account)


@router.delete("/{id}", status_code=204)
def delete_account(id: int, session: Db) -> None:
    account = get_or_404(session, Account, id, "Účet neexistuje.")
    session.delete(account)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(409, "Účet sa používa, najprv zmaž alebo presuň naviazané záznamy.")
