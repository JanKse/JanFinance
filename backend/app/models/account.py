from datetime import date
from enum import StrEnum

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AccountKind(StrEnum):
    bezny = "bezny"
    hotovost = "hotovost"
    sporiaci = "sporiaci"


class Currency(StrEnum):
    EUR = "EUR"
    CZK = "CZK"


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


class AccountRate(Base):
    """Interest rate valid since a day. The latest one is also stored in the account."""

    __tablename__ = "account_rates"

    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), primary_key=True
    )
    since: Mapped[date] = mapped_column(primary_key=True)
    rate: Mapped[float]
    tax_rate: Mapped[float]
