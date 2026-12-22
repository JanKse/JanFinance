from datetime import date

from sqlalchemy import case, func, or_, select

from app.models import Account, Transaction, TransactionType
from app.repositories.base import Repository
from app.repositories.transaction_repository import touches


class AccountRepository(Repository[Account]):
    model = Account

    async def all(self) -> list[Account]:
        return list(await self.session.scalars(select(Account).order_by(Account.id)))

    async def balance(self, account: Account, as_of: date) -> int:
        """Balance at the end of the as_of day, zero before the account was opened."""
        if as_of < account.opened_on:
            return 0
        incoming = or_(
            Transaction.to_account_id == account.id,
            Transaction.type == TransactionType.prijem,
        )
        signed = case(
            # A transfer between currencies credits a different amount than it debits.
            (incoming, func.coalesce(Transaction.to_amount, Transaction.amount)),
            else_=-Transaction.amount,
        )
        moved = await self.session.scalar(
            select(func.coalesce(func.sum(signed), 0)).where(
                touches(account.id), Transaction.date <= as_of
            )
        )
        return account.opening + (moved or 0)

    async def first_transaction_date(self, account_id: int) -> date | None:
        return await self.session.scalar(
            select(func.min(Transaction.date)).where(touches(account_id))
        )
