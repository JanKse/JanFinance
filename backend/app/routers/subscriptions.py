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
def list_subscriptions(session: SessionDep) -> list[SubscriptionOut]:
    return [subscription_out(row) for row in SubscriptionRepository(session).all()]


@router.post("", status_code=201)
def create_subscription(body: SubscriptionIn, session: SessionDep) -> SubscriptionOut:
    found(AccountRepository(session).get(body.account_id), "Účet neexistuje.")
    row = SubscriptionRepository(session).add(Subscription(**body.model_dump()))
    session.commit()
    return subscription_out(row)


@router.put("/{id}")
def update_subscription(id: int, body: SubscriptionIn, session: SessionDep) -> SubscriptionOut:
    row = found(SubscriptionRepository(session).get(id), "Predplatné neexistuje.")
    found(AccountRepository(session).get(body.account_id), "Účet neexistuje.")
    for name, value in body.model_dump().items():
        setattr(row, name, value)
    session.commit()
    return subscription_out(row)


@router.delete("/{id}", status_code=204)
def delete_subscription(id: int, session: SessionDep) -> None:
    """Recorded payments stay among the transactions."""
    subscriptions = SubscriptionRepository(session)
    subscriptions.delete(found(subscriptions.get(id), "Predplatné neexistuje."))
    session.commit()


@router.post("/{id}/pay", status_code=201)
def pay(id: int, body: PaymentIn, session: SessionDep) -> TransactionOut:
    """Records the payment for the next due date and moves the date forward."""
    return TransactionOut.model_validate(pay_subscription(session, id, body))
