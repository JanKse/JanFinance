from fastapi import APIRouter

from app.database import SessionDep
from app.errors import found
from app.models import Subscription
from app.repositories import AccountRepository, SubscriptionRepository
from app.schemas.subscription import PaymentIn, SubscriptionIn, SubscriptionOut
from app.schemas.transaction import TransactionOut
from app.services.subscriptions import pay_subscription, subscription_out

router = APIRouter(prefix="/api/subscriptions", tags=["subscriptions"])


@router.get("")
async def list_subscriptions(session: SessionDep) -> list[SubscriptionOut]:
    return [subscription_out(row) for row in await SubscriptionRepository(session).all()]


@router.post("", status_code=201)
async def create_subscription(body: SubscriptionIn, session: SessionDep) -> SubscriptionOut:
    found(await AccountRepository(session).get(body.account_id), "Účet neexistuje.")
    row = await SubscriptionRepository(session).add(Subscription(**body.model_dump()))
    await session.commit()
    return subscription_out(row)


@router.put("/{id}")
async def update_subscription(
    id: int, body: SubscriptionIn, session: SessionDep
) -> SubscriptionOut:
    row = found(await SubscriptionRepository(session).get(id), "Opakovaná platba neexistuje.")
    found(await AccountRepository(session).get(body.account_id), "Účet neexistuje.")
    for name, value in body.model_dump().items():
        setattr(row, name, value)
    await session.commit()
    return subscription_out(row)


@router.delete("/{id}", status_code=204)
async def delete_subscription(id: int, session: SessionDep) -> None:
    """Recorded payments stay among the transactions."""
    subscriptions = SubscriptionRepository(session)
    await subscriptions.delete(found(await subscriptions.get(id), "Opakovaná platba neexistuje."))
    await session.commit()


@router.post("/{id}/pay", status_code=201)
async def pay(id: int, body: PaymentIn, session: SessionDep) -> TransactionOut:
    """Records the payment for the next due date and moves the date forward."""
    return TransactionOut.model_validate(await pay_subscription(session, id, body))
