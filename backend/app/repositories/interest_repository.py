from datetime import date

from sqlalchemy import select

from app.models import InterestPosting
from app.repositories.base import Repository


class InterestRepository(Repository[InterestPosting]):
    model = InterestPosting

    async def posted_months(self, account_id: int) -> set[date]:
        query = select(InterestPosting.month).filter_by(account_id=account_id)
        return set(await self.session.scalars(query))
