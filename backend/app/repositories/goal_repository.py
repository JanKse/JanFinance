from sqlalchemy import select

from app.models import Goal
from app.repositories.base import Repository


class GoalRepository(Repository[Goal]):
    model = Goal

    def all(self) -> list[Goal]:
        return list(self.session.scalars(select(Goal).order_by(Goal.id)))
