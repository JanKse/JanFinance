from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Query

from app.database import SessionDep
from app.errors import ConflictError, InvalidError, found
from app.models import AccountKind
from app.repositories import AccountRepository, PlanRepository
from app.schemas.projection import PlanBody, ProjectionPoint
from app.services.projection import project

router = APIRouter(prefix="/api", tags=["projection"])


@router.get("/plan")
async def get_plan(session: SessionDep) -> PlanBody | None:
    plan = await PlanRepository(session).current()
    return PlanBody.model_validate(plan) if plan else None


@router.put("/plan")
async def put_plan(body: PlanBody, session: SessionDep) -> PlanBody:
    account = found(await AccountRepository(session).get(body.main_account_id), "Účet neexistuje.")
    if account.kind == AccountKind.sporiaci:
        raise InvalidError("Hlavný účet nemôže byť sporiaci.")
    plan = await PlanRepository(session).save(**body.model_dump())
    await session.commit()
    return PlanBody.model_validate(plan)


@router.get("/projection")
async def get_projection(
    session: SessionDep, months: Annotated[int, Query(ge=1, le=360)] = 12
) -> list[ProjectionPoint]:
    plan = await PlanRepository(session).current()
    if plan is None:
        raise ConflictError("Najprv nastav plán s hlavným účtom, príjmom a výdavkami.")
    return await project(session, plan, months, Date.today())
