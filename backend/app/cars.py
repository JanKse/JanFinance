from datetime import date as Date
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import ForeignKey, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from .db import Base, get_or_404, get_session
from .transactions import Transaction, TransactionIn, TransactionType, add_transaction

router = APIRouter(prefix="/api/cars", tags=["cars"])
Db = Annotated[Session, Depends(get_session)]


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


class CarIn(BaseModel):
    name: str = Field(min_length=1)


class CarOut(CarIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class CarCostIn(BaseModel):
    date: Date
    amount: int = Field(gt=0)
    account_id: int
    kind: CarCostKind
    litres: float | None = Field(None, gt=0)
    odometer: int | None = Field(None, ge=0)
    note: str = ""


class CarCostOut(CarCostIn):
    transaction_id: int


def cost_out(transaction: Transaction, cost: CarCost) -> CarCostOut:
    return CarCostOut(
        transaction_id=transaction.id,
        date=transaction.date,
        amount=transaction.amount,
        account_id=transaction.account_id,
        note=transaction.note,
        kind=cost.kind,
        litres=cost.litres,
        odometer=cost.odometer,
    )


@router.get("")
def list_cars(session: Db) -> list[CarOut]:
    return list(session.scalars(select(Car).order_by(Car.id)))


@router.post("", status_code=201)
def create_car(body: CarIn, session: Db) -> CarOut:
    car = Car(**body.model_dump())
    session.add(car)
    session.commit()
    return car


@router.put("/{id}")
def update_car(id: int, body: CarIn, session: Db) -> CarOut:
    car = get_or_404(session, Car, id, "Auto neexistuje.")
    for name, value in body.model_dump().items():
        setattr(car, name, value)
    session.commit()
    return car


@router.delete("/{id}", status_code=204)
def delete_car(id: int, session: Db) -> None:
    """Car expenses stay among the transactions."""
    session.delete(get_or_404(session, Car, id, "Auto neexistuje."))
    session.commit()


@router.get("/{id}/costs")
def list_costs(id: int, session: Db) -> list[CarCostOut]:
    get_or_404(session, Car, id, "Auto neexistuje.")
    rows = session.execute(
        select(Transaction, CarCost)
        .join(CarCost, CarCost.transaction_id == Transaction.id)
        .where(CarCost.car_id == id)
        .order_by(Transaction.date.desc(), Transaction.id.desc())
    )
    return [cost_out(transaction, cost) for transaction, cost in rows]


@router.post("/{id}/costs", status_code=201)
def create_cost(id: int, body: CarCostIn, session: Db) -> CarCostOut:
    get_or_404(session, Car, id, "Auto neexistuje.")
    transaction = add_transaction(
        session,
        TransactionIn(
            date=body.date,
            type=TransactionType.vydavok,
            amount=body.amount,
            account_id=body.account_id,
            category="Auto",
            note=body.note,
        ),
    )
    cost = CarCost(
        transaction_id=transaction.id,
        car_id=id,
        kind=body.kind,
        litres=body.litres,
        odometer=body.odometer,
    )
    session.add(cost)
    session.commit()
    return cost_out(transaction, cost)
