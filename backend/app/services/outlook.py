"""Known future changes of an account, shared by the projection, goals and interest estimates."""

from datetime import date as Date

from sqlalchemy.ext.asyncio import AsyncSession

from app.dates import add_months
from app.models import Account, Subscription, TransactionType
from app.repositories import SubscriptionRepository, TransactionRepository


class Outlook:
    """Recurring payments from their due date, recorded future expenses and accounts opened later.

    Recorded future income and transfers are left out, the estimated income and planned deposits
    already stand for them.
    """

    def __init__(
        self,
        subscriptions: list[Subscription],
        expenses: dict[int, dict[Date, int]],
        today: Date,
    ):
        self.subscriptions = subscriptions
        self.expenses = expenses
        self.today = today

    @classmethod
    async def load(cls, session: AsyncSession, today: Date) -> "Outlook":
        return cls(
            await SubscriptionRepository(session).active_expenses(),
            await TransactionRepository(session).daily_totals_after(TransactionType.vydavok, today),
            today,
        )

    def change(self, account: Account, month: int) -> int:
        """Change in the given month from today, 1 is the first one."""
        start, end = add_months(self.today, month - 1), add_months(self.today, month)
        change = account.opening if start < account.opened_on <= end else 0
        for row in self.subscriptions:
            if row.account_id == account.id and row.next_due <= end:
                change -= row.amount
        for day, amount in self.expenses.get(account.id, {}).items():
            if start < day <= end:
                change -= amount
        return change
