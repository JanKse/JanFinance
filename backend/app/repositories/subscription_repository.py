from datetime import date

from sqlalchemy import select

from app.dates import month_end
from app.models import Subscription, SubscriptionPayment, SubscriptionType
from app.repositories.base import Repository


class SubscriptionRepository(Repository[Subscription]):
    model = Subscription

    async def all(self, *, active_only: bool = False) -> list[Subscription]:
        """Nearest due date first."""
        query = select(Subscription).order_by(Subscription.next_due, Subscription.id)
        if active_only:
            query = query.where(Subscription.active)
        return list(await self.session.scalars(query))

    async def active_expenses(self) -> list[Subscription]:
        return [
            row for row in await self.all(active_only=True) if row.type == SubscriptionType.vydavok
        ]


class SubscriptionPaymentRepository(Repository[SubscriptionPayment]):
    model = SubscriptionPayment

    async def is_paid(self, subscription_id: int, due: date) -> bool:
        """Whether the month of the due date is paid. The day can change in the meantime."""
        query = select(SubscriptionPayment).where(
            SubscriptionPayment.subscription_id == subscription_id,
            SubscriptionPayment.due.between(due.replace(day=1), month_end(due)),
        )
        return (await self.session.scalars(query)).first() is not None
