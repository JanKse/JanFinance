from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from .db import found, get_session
from .models import Car, CarCost, CarCostKind, Transaction, TransactionType
from .repositories import CarCostRepository, CarRepository
from .transactions import TransactionIn, add_transaction

router = APIRouter(prefix="/api/cars", tags=["cars"])
Db = Annotated[Session, Depends(get_session)]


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
    return [CarOut.model_validate(car) for car in CarRepository(session).all()]


@router.post("", status_code=201)
def create_car(body: CarIn, session: Db) -> CarOut:
    car = CarRepository(session).add(Car(**body.model_dump()))
    session.commit()
    return CarOut.model_validate(car)


@router.put("/{id}")
def update_car(id: int, body: CarIn, session: Db) -> CarOut:
    car = found(CarRepository(session).get(id), "Auto neexistuje.")
    for name, value in body.model_dump().items():
        setattr(car, name, value)
    session.commit()
    return CarOut.model_validate(car)


@router.delete("/{id}", status_code=204)
def delete_car(id: int, session: Db) -> None:
    """Car expenses stay among the transactions."""
    cars = CarRepository(session)
    cars.delete(found(cars.get(id), "Auto neexistuje."))
    session.commit()


@router.get("/{id}/costs")
def list_costs(id: int, session: Db) -> list[CarCostOut]:
    found(CarRepository(session).get(id), "Auto neexistuje.")
    rows = CarCostRepository(session).for_car(id)
    return [cost_out(transaction, cost) for transaction, cost in rows]


@router.post("/{id}/costs", status_code=201)
def create_cost(id: int, body: CarCostIn, session: Db) -> CarCostOut:
    found(CarRepository(session).get(id), "Auto neexistuje.")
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
    CarCostRepository(session).add(cost)
    session.commit()
    return cost_out(transaction, cost)
