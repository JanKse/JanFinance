from fastapi import APIRouter

from app.database import SessionDep
from app.errors import found
from app.models import Car
from app.repositories import CarCostRepository, CarRepository
from app.schemas.car import CarCostIn, CarCostOut, CarIn, CarOut
from app.services.cars import add_car_cost, cost_out, update_car_cost

router = APIRouter(prefix="/api/cars", tags=["cars"])


@router.get("")
async def list_cars(session: SessionDep) -> list[CarOut]:
    return [CarOut.model_validate(car) for car in await CarRepository(session).all()]


@router.post("", status_code=201)
async def create_car(body: CarIn, session: SessionDep) -> CarOut:
    car = await CarRepository(session).add(Car(**body.model_dump()))
    await session.commit()
    return CarOut.model_validate(car)


@router.put("/{id}")
async def update_car(id: int, body: CarIn, session: SessionDep) -> CarOut:
    car = found(await CarRepository(session).get(id), "Auto neexistuje.")
    for name, value in body.model_dump().items():
        setattr(car, name, value)
    await session.commit()
    return CarOut.model_validate(car)


@router.delete("/{id}", status_code=204)
async def delete_car(id: int, session: SessionDep) -> None:
    """Car expenses stay among the transactions."""
    cars = CarRepository(session)
    await cars.delete(found(await cars.get(id), "Auto neexistuje."))
    await session.commit()


@router.get("/{id}/costs")
async def list_costs(id: int, session: SessionDep) -> list[CarCostOut]:
    found(await CarRepository(session).get(id), "Auto neexistuje.")
    rows = await CarCostRepository(session).for_car(id)
    return [cost_out(transaction, cost) for transaction, cost in rows]


@router.post("/{id}/costs", status_code=201)
async def create_cost(id: int, body: CarCostIn, session: SessionDep) -> CarCostOut:
    return await add_car_cost(session, id, body)


@router.put("/{id}/costs/{transaction_id}")
async def update_cost(
    id: int, transaction_id: int, body: CarCostIn, session: SessionDep
) -> CarCostOut:
    """The cost is deleted together with its transaction."""
    return await update_car_cost(session, id, transaction_id, body)
