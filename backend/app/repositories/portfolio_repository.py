from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PortfolioPosition, PortfolioSync, PortfolioValue


class PortfolioRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def latest(self) -> PortfolioValue | None:
        query = select(PortfolioValue).order_by(PortfolioValue.date.desc()).limit(1)
        return await self.session.scalar(query)

    async def history(self, currency: str) -> list[PortfolioValue]:
        """Oldest first."""
        query = (
            select(PortfolioValue)
            .where(PortfolioValue.currency == currency)
            .order_by(PortfolioValue.date)
        )
        return list(await self.session.scalars(query))

    async def positions(self) -> list[PortfolioPosition]:
        query = select(PortfolioPosition).order_by(PortfolioPosition.symbol, PortfolioPosition.id)
        return list(await self.session.scalars(query))

    async def save(
        self, values: Iterable[PortfolioValue], positions: Iterable[PortfolioPosition]
    ) -> None:
        for value in values:
            await self.session.merge(value)
        await self.session.execute(delete(PortfolioPosition))
        self.session.add_all(positions)

    async def sync_state(self) -> PortfolioSync | None:
        return await self.session.get(PortfolioSync, 1)

    async def start_sync(self, at: datetime) -> PortfolioSync:
        return await self.session.merge(PortfolioSync(id=1, attempted_at=at))
