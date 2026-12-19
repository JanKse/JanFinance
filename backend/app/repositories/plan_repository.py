from sqlalchemy.orm import Session

from app.models import Plan


class PlanRepository:
    def __init__(self, session: Session):
        self.session = session

    def current(self) -> Plan | None:
        return self.session.get(Plan, 1)

    def save(self, **values: int) -> Plan:
        return self.session.merge(Plan(id=1, **values))
