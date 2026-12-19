"""Investments downloaded from IBKR. Amounts are in hundredths of their currency."""

from datetime import date as Date
from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class PortfolioValue(Base):
    """Value of the whole portfolio at the end of a day, in its base currency."""

    __tablename__ = "portfolio_values"

    date: Mapped[Date] = mapped_column(primary_key=True)
    currency: Mapped[str]
    total: Mapped[int]
    cash: Mapped[int]


class PortfolioPosition(Base):
    """Current holdings only, replaced by every download."""

    __tablename__ = "portfolio_positions"

    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str]
    description: Mapped[str]
    category: Mapped[str]
    isin: Mapped[str | None]
    currency: Mapped[str]
    quantity: Mapped[float]
    price: Mapped[float]
    value: Mapped[int]
    cost: Mapped[int | None]
    unrealized_pnl: Mapped[int | None]
    fx_rate_to_base: Mapped[float]
    # Loaded together with the position, async sessions cannot do it on access.
    lots: Mapped[list["PortfolioLot"]] = relationship(
        lazy="selectin", order_by="(PortfolioLot.opened_on, PortfolioLot.id)", passive_deletes=True
    )


class PortfolioLot(Base):
    """One purchase (or short sale) that is still open."""

    __tablename__ = "portfolio_lots"

    id: Mapped[int] = mapped_column(primary_key=True)
    position_id: Mapped[int] = mapped_column(
        ForeignKey("portfolio_positions.id", ondelete="CASCADE"), index=True
    )
    opened_on: Mapped[Date | None]
    quantity: Mapped[float]
    open_price: Mapped[float | None]
    value: Mapped[int]
    cost: Mapped[int | None]
    unrealized_pnl: Mapped[int | None]


class PortfolioDeposit(Base):
    """Money moved to the IBKR account, negative when withdrawn."""

    __tablename__ = "portfolio_deposits"

    id: Mapped[int] = mapped_column(primary_key=True)
    date: Mapped[Date] = mapped_column(index=True)
    currency: Mapped[str]
    amount: Mapped[int]
    amount_base: Mapped[int]


class PortfolioSync(Base):
    """A single row with id 1. Times are in UTC."""

    __tablename__ = "portfolio_sync"

    id: Mapped[int] = mapped_column(primary_key=True)
    attempted_at: Mapped[datetime | None]
    succeeded_at: Mapped[datetime | None]
    error: Mapped[str | None]
    # First day with known deposits, null while the Flex Query does not contain them.
    deposits_since: Mapped[Date | None]
