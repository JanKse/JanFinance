from datetime import date as Date

from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ExchangeRate(Base):
    """One row per currency and fetch day, so that the API is called at most once a day."""

    __tablename__ = "exchange_rates"

    currency: Mapped[str] = mapped_column(primary_key=True)
    fetched_on: Mapped[Date] = mapped_column(primary_key=True)
    date: Mapped[Date]
    per_eur: Mapped[float]
