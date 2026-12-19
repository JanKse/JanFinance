from fastapi import APIRouter

from app.database import SessionDep
from app.errors import found
from app.models import Goal
from app.repositories import GoalRepository
from app.schemas.goal import GoalIn, GoalOut
from app.services.goals import all_goals, save_goal

router = APIRouter(prefix="/api/goals", tags=["goals"])


@router.get("")
async def list_goals(session: SessionDep) -> list[GoalOut]:
    return await all_goals(session)


@router.post("", status_code=201)
async def create_goal(body: GoalIn, session: SessionDep) -> GoalOut:
    return await save_goal(session, Goal(), body)


@router.put("/{id}")
async def update_goal(id: int, body: GoalIn, session: SessionDep) -> GoalOut:
    return await save_goal(
        session, found(await GoalRepository(session).get(id), "Cieľ neexistuje."), body
    )


@router.delete("/{id}", status_code=204)
async def delete_goal(id: int, session: SessionDep) -> None:
    goals = GoalRepository(session)
    await goals.delete(found(await goals.get(id), "Cieľ neexistuje."))
    await session.commit()
