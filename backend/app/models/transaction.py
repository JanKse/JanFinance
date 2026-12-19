from datetime import date as Date
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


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
