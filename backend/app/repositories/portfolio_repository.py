from collections.abc import Iterable
from datetime import date, datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PortfolioDeposit, PortfolioPosition, PortfolioSync, PortfolioValue


class PortfolioRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def latest(self) -> PortfolioValue | None:
        query = select(PortfolioValue).order_by(PortfolioValue.date.desc()).limit(1)
        return await self.session.scalar(query)

    async def history(self) -> list[PortfolioValue]:
        """Oldest first."""
        return list(
            await self.session.scalars(select(PortfolioValue).order_by(PortfolioValue.date))
        )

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

    async def deposits(self, after: date | None = None) -> list[PortfolioDeposit]:
        """Oldest first."""
        query = select(PortfolioDeposit).order_by(PortfolioDeposit.date, PortfolioDeposit.id)
        if after is not None:
            query = query.where(PortfolioDeposit.date > after)
        return list(await self.session.scalars(query))

    async def replace_deposits(self, since: date, deposits: Iterable[PortfolioDeposit]) -> None:
        """Older ones are no longer in the statement and stay stored."""
        await self.session.execute(delete(PortfolioDeposit).where(PortfolioDeposit.date >= since))
        self.session.add_all(deposits)

    async def sync_state(self) -> PortfolioSync | None:
        return await self.session.get(PortfolioSync, 1)

    async def start_sync(self, at: datetime) -> PortfolioSync:
        return await self.session.merge(PortfolioSync(id=1, attempted_at=at))
