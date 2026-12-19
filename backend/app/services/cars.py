from sqlalchemy.orm import Session

from app.errors import found
from app.models import CarCost, Transaction, TransactionType
from app.repositories import CarCostRepository, CarRepository
from app.schemas.car import CarCostIn, CarCostOut
from app.schemas.transaction import TransactionIn
from app.services.transactions import add_transaction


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


def add_car_cost(session: Session, id: int, body: CarCostIn) -> CarCostOut:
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
