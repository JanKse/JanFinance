from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Plan


class PlanRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def current(self) -> Plan | None:
        return await self.session.get(Plan, 1)

    async def delete(self, plan: Plan) -> None:
        await self.session.delete(plan)

    async def save(self, **values) -> Plan:
        return await self.session.merge(Plan(id=1, **values))
