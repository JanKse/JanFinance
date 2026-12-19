from sqlalchemy import select
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import ExchangeRate


class RateRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def latest(self) -> ExchangeRate | None:
        query = select(ExchangeRate).order_by(ExchangeRate.fetched_on.desc()).limit(1)
        return await self.session.scalar(query)

    async def save(self, rate: ExchangeRate) -> ExchangeRate:
        """Replaces a rate fetched on the same day, even by a request running in parallel."""
        values = {"date": rate.date, "czk_per_eur": rate.czk_per_eur}
        query = insert(ExchangeRate).values(fetched_on=rate.fetched_on, **values)
        await self.session.execute(
            query.on_conflict_do_update(index_elements=["fetched_on"], set_=values)
        )
        return rate
