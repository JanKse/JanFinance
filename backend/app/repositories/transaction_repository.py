from collections import defaultdict
from datetime import date

from sqlalchemy import ColumnElement, func, or_, select

from app.models import CarCost, InterestPosting, Transaction, TransactionType
from app.repositories.base import Repository


def touches(account_id: int) -> ColumnElement[bool]:
    """Transactions from or to the account."""
    return or_(Transaction.account_id == account_id, Transaction.to_account_id == account_id)


class TransactionRepository(Repository[Transaction]):
    model = Transaction

    async def search(
        self,
        *,
        account_id: int | None,
        since: date | None,
        until: date | None,
        limit: int,
        offset: int,
    ) -> list[Transaction]:
        """Newest first."""
        query = select(Transaction).order_by(Transaction.date.desc(), Transaction.id.desc())
        if account_id is not None:
            query = query.where(touches(account_id))
        if since is not None:
            query = query.where(Transaction.date >= since)
        if until is not None:
            query = query.where(Transaction.date <= until)
        return list(await self.session.scalars(query.limit(limit).offset(offset)))

    async def daily_changes(self, account_id: int) -> dict[date, int]:
        """Net change of the account balance by day."""
        changes: dict[date, int] = defaultdict(int)
        for t in await self.session.scalars(select(Transaction).where(touches(account_id))):
            if t.to_account_id == account_id:
                changes[t.date] += t.to_amount or t.amount
            else:
                changes[t.date] += t.amount if t.type == TransactionType.prijem else -t.amount
        return changes

    async def daily_totals_after(
        self, type: TransactionType, day: date
    ) -> dict[int, dict[date, int]]:
        """Sums of future transactions by account id and day."""
        query = (
            select(Transaction.account_id, Transaction.date, func.sum(Transaction.amount))
            .where(Transaction.type == type, Transaction.date > day)
            .group_by(Transaction.account_id, Transaction.date)
        )
        totals: dict[int, dict[date, int]] = defaultdict(dict)
        for account_id, date_, total in await self.session.execute(query):
            totals[account_id][date_] = total
        return totals

    async def first_income_date(self) -> date | None:
        """Without interest, the same as monthly_totals with with_interest=False."""
        return await self.session.scalar(
            select(func.min(Transaction.date)).where(
                Transaction.type == TransactionType.prijem,
                Transaction.id.not_in(select(InterestPosting.transaction_id)),
            )
        )

    async def totals(
        self, type: TransactionType, since: date, until: date, *, car_only: bool = False
    ) -> dict[int, int]:
        """Sums by account id, each in the currency of its account."""
        query = (
            select(Transaction.account_id, func.sum(Transaction.amount))
            .where(Transaction.type == type, Transaction.date.between(since, until))
            .group_by(Transaction.account_id)
        )
        if car_only:
            query = query.join(CarCost, CarCost.transaction_id == Transaction.id)
        return {account_id: total for account_id, total in await self.session.execute(query)}

    async def monthly_totals(
        self,
        type: TransactionType,
        since: date,
        until: date,
        *,
        car_only: bool = False,
        with_interest: bool = True,
    ) -> dict[date, dict[int, int]]:
        """Like totals, for every month (its first day) with any transaction."""
        month = func.strftime("%Y-%m-01", Transaction.date)
        query = (
            select(month, Transaction.account_id, func.sum(Transaction.amount))
            .where(Transaction.type == type, Transaction.date.between(since, until))
            .group_by(month, Transaction.account_id)
        )
        if car_only:
            query = query.join(CarCost, CarCost.transaction_id == Transaction.id)
        if not with_interest:
            query = query.where(Transaction.id.not_in(select(InterestPosting.transaction_id)))
        totals: dict[date, dict[int, int]] = defaultdict(dict)
        for first_day, account_id, total in await self.session.execute(query):
            totals[date.fromisoformat(first_day)][account_id] = total
        return totals
