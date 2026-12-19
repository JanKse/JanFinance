from sqlalchemy.ext.asyncio import AsyncSession

from app.database import Base


class Repository[M: Base]:
    model: type[M]

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get(self, id: int) -> M | None:
        return await self.session.get(self.model, id)

    async def add(self, row: M) -> M:
        """Flushes, so that the generated id is available."""
        self.session.add(row)
        await self.session.flush()
        return row

    async def delete(self, row: M) -> None:
        await self.session.delete(row)
