from datetime import date as Date

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class InterestPosting(Base):
    """Links credited interest to its month. A month can be credited only once."""

    __tablename__ = "interest_postings"
    __table_args__ = (UniqueConstraint("account_id", "month"),)

    transaction_id: Mapped[int] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), primary_key=True
    )
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    month: Mapped[Date]
