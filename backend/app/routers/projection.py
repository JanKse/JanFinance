from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Query

from app.database import SessionDep
from app.errors import ConflictError, InvalidError, found
from app.models import AccountKind
from app.repositories import AccountRepository, PlanRepository
from app.schemas.projection import PlanBody, PlanOut, ProjectionPoint
from app.services.income import plan_out
from app.services.projection import project

router = APIRouter(prefix="/api", tags=["projection"])


@router.get("/plan")
async def get_plan(session: SessionDep) -> PlanOut | None:
    plan = await PlanRepository(session).current()
    return await plan_out(session, plan, Date.today()) if plan else None


@router.put("/plan")
async def put_plan(body: PlanBody, session: SessionDep) -> PlanOut:
    account = found(await AccountRepository(session).get(body.main_account_id), "Účet neexistuje.")
    if account.kind == AccountKind.sporiaci:
        raise InvalidError("Hlavný účet nemôže byť sporiaci.")
    plan = await PlanRepository(session).save(**body.model_dump())
    # Before the commit. An unavailable exchange rate must not report a saved plan as failed.
    result = await plan_out(session, plan, Date.today())
    await session.commit()
    return result


@router.delete("/plan", status_code=204)
async def delete_plan(session: SessionDep) -> None:
    plans = PlanRepository(session)
    await plans.delete(found(await plans.current(), "Plán neexistuje."))
    await session.commit()


@router.get("/projection")
async def get_projection(
    session: SessionDep, months: Annotated[int, Query(ge=1, le=360)] = 12
) -> list[ProjectionPoint]:
    plan = await PlanRepository(session).current()
    if plan is None:
        raise ConflictError("Najprv nastav plán s hlavným účtom a výdavkami.")
    return await project(session, plan, months, Date.today())
