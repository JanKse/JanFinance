from datetime import date

from sqlalchemy import select

from app.models import Subscription, SubscriptionPayment
from app.repositories.base import Repository


class SubscriptionRepository(Repository[Subscription]):
    model = Subscription

    async def all(self, *, active_only: bool = False) -> list[Subscription]:
        """Nearest due date first."""
        query = select(Subscription).order_by(Subscription.next_due, Subscription.id)
        if active_only:
            query = query.where(Subscription.active)
        return list(await self.session.scalars(query))


class SubscriptionPaymentRepository(Repository[SubscriptionPayment]):
    model = SubscriptionPayment

    async def is_paid(self, subscription_id: int, due: date) -> bool:
        query = select(SubscriptionPayment).filter_by(subscription_id=subscription_id, due=due)
        return await self.session.scalar(query) is not None
