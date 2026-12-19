from sqlalchemy import select

from app.models import Goal
from app.repositories.base import Repository


class GoalRepository(Repository[Goal]):
    model = Goal

    async def all(self) -> list[Goal]:
        return list(await self.session.scalars(select(Goal).order_by(Goal.id)))
