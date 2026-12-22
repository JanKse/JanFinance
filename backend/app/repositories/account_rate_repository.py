from datetime import date

from sqlalchemy import delete, select

from app.models import AccountRate
from app.repositories.base import Repository


class AccountRateRepository(Repository[AccountRate]):
    model = AccountRate

    async def for_account(self, account_id: int) -> list[AccountRate]:
        """Oldest first."""
        query = select(AccountRate).filter_by(account_id=account_id).order_by(AccountRate.since)
        return list(await self.session.scalars(query))

    async def change(self, account_id: int, since: date, rate: float, tax_rate: float) -> None:
        """Applies from the given day on, later changes are replaced."""
        await self.session.execute(
            delete(AccountRate).where(
                AccountRate.account_id == account_id, AccountRate.since >= since
            )
        )
        await self.add(
            AccountRate(account_id=account_id, since=since, rate=rate, tax_rate=tax_rate)
        )
