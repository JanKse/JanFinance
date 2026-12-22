from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFoundError, found
from app.models import CarCost, Transaction, TransactionType
from app.repositories import CarCostRepository, CarRepository, TransactionRepository
from app.schemas.car import CarCostIn, CarCostOut
from app.schemas.transaction import TransactionIn
from app.services.transactions import add_transaction, check_accounts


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


def expense(body: CarCostIn) -> TransactionIn:
    return TransactionIn(
        date=body.date,
        type=TransactionType.vydavok,
        amount=body.amount,
        account_id=body.account_id,
        category="Auto",
        note=body.note,
    )


async def add_car_cost(session: AsyncSession, id: int, body: CarCostIn) -> CarCostOut:
    found(await CarRepository(session).get(id), "Auto neexistuje.")
    transaction = await add_transaction(session, expense(body))
    cost = CarCost(
        transaction_id=transaction.id,
        car_id=id,
        kind=body.kind,
        litres=body.litres,
        odometer=body.odometer,
    )
    await CarCostRepository(session).add(cost)
    await session.commit()
    return cost_out(transaction, cost)


async def update_car_cost(
    session: AsyncSession, id: int, transaction_id: int, body: CarCostIn
) -> CarCostOut:
    cost = await CarCostRepository(session).get(transaction_id)
    if cost is None or cost.car_id != id:
        raise NotFoundError("Náklad neexistuje.")
    transaction = found(
        await TransactionRepository(session).get(transaction_id), "Transakcia neexistuje."
    )
    await check_accounts(session, expense(body))
    # The category stays, it may have been changed among the transactions.
    for name in ("date", "amount", "account_id", "note"):
        setattr(transaction, name, getattr(body, name))
    for name in ("kind", "litres", "odometer"):
        setattr(cost, name, getattr(body, name))
    await session.commit()
    return cost_out(transaction, cost)
