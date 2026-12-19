from datetime import date as Date

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Goal(Base):
    """Every goal has its own savings account, the target is in its currency."""

    __tablename__ = "goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    target: Mapped[int]
    deadline: Mapped[Date | None]
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), unique=True)
