from enum import StrEnum

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class CarCostKind(StrEnum):
    tankovanie = "tankovanie"
    servis = "servis"
    stk = "stk"
    pzp = "pzp"


class Car(Base):
    __tablename__ = "cars"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]


class CarCost(Base):
    """Car details of an expense. Amount, date and account live only in the transaction."""

    __tablename__ = "car_costs"

    transaction_id: Mapped[int] = mapped_column(
        ForeignKey("transactions.id", ondelete="CASCADE"), primary_key=True
    )
    car_id: Mapped[int] = mapped_column(ForeignKey("cars.id", ondelete="CASCADE"), index=True)
    kind: Mapped[CarCostKind]
    litres: Mapped[float | None]
    odometer: Mapped[int | None]
