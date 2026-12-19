from sqlalchemy.ext.asyncio import AsyncSession

from app.dates import next_date
from app.errors import ConflictError, found
from app.models import Subscription, SubscriptionPayment, Transaction, TransactionType
from app.repositories import SubscriptionPaymentRepository, SubscriptionRepository
from app.schemas.subscription import PaymentIn, SubscriptionIn, SubscriptionOut
from app.schemas.transaction import TransactionIn
from app.services.transactions import add_transaction


def subscription_out(row: Subscription) -> SubscriptionOut:
    fields = {name: getattr(row, name) for name in SubscriptionIn.model_fields}
    return SubscriptionOut(id=row.id, **fields)


async def pay_subscription(session: AsyncSession, id: int, body: PaymentIn) -> Transaction:
    """Records the payment for the next due date and moves the date forward."""
    row = found(await SubscriptionRepository(session).get(id), "Opakovaná platba neexistuje.")
    if not row.active:
        raise ConflictError("Opakovaná platba nie je aktívna.")
    payments = SubscriptionPaymentRepository(session)
    if await payments.is_paid(id, row.next_due):
        raise ConflictError("Tento termín je už zapísaný.")
    transaction = await add_transaction(
        session,
        TransactionIn(
            date=body.date or row.next_due,
            type=TransactionType(row.type),
            amount=body.amount or row.amount,
            account_id=row.account_id,
            category=row.category,
            note=row.name,
        ),
    )
    await payments.add(
        SubscriptionPayment(transaction_id=transaction.id, subscription_id=id, due=row.next_due)
    )
    row.next_due = next_date(row.next_due, row.due_day)
    await session.commit()
    return transaction
