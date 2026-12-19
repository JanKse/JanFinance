from datetime import date as Date
from enum import StrEnum

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SubscriptionType(StrEnum):
    vydavok = "vydavok"
    prijem = "prijem"


class Subscription(Base):
    """Any payment repeated every month, incoming or outgoing."""

    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]
    type: Mapped[SubscriptionType]
    amount: Mapped[int]
    next_due: Mapped[Date]
    due_day: Mapped[int]
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"), index=True)
    category: Mapped[str]
    active: Mapped[bool]


class SubscriptionPayment(Base):
    """Links a payment to its subscription. A due date can be paid only once."""

    __tablename__ = "subscription_payments"
    __table_args__ = (UniqueConstraint("subscription_id", "due"),)

    transaction_id: Mapped[int] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), primary_key=True
    )
    subscription_id: Mapped[int] = mapped_column(ForeignKey("subscriptions.id", ondelete="CASCADE"))
    due: Mapped[Date]
