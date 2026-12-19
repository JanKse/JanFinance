from enum import StrEnum

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class IncomeMethod(StrEnum):
    priemer = "priemer"
    median = "median"


class Plan(Base):
    """A single row with id 1. Amounts are in the currency of the main account."""

    __tablename__ = "plan"

    id: Mapped[int] = mapped_column(primary_key=True)
    main_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    monthly_income: Mapped[int]
    monthly_expenses: Mapped[int]
    income_method: Mapped[IncomeMethod]
    income_months: Mapped[int]
    minimum_income: Mapped[int | None]
