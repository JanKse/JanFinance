from sqlalchemy import select

from ..models import Goal
from .base import Repository


class GoalRepository(Repository[Goal]):
    model = Goal

    def all(self) -> list[Goal]:
        return list(self.session.scalars(select(Goal).order_by(Goal.id)))
