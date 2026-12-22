from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.dates import next_date, on_day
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
    if body.due != row.next_due:
        # An outdated screen or a repeated request would otherwise pay the next month.
        raise ConflictError("Tento termín už nie je aktuálny, obnov stránku.")
    payments = SubscriptionPaymentRepository(session)
    if await payments.is_paid(id, row.next_due):
        raise ConflictError("Tento mesiac je už zapísaný, posuň najbližší termín.")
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
    try:
        await payments.add(
            SubscriptionPayment(transaction_id=transaction.id, subscription_id=id, due=row.next_due)
        )
    except IntegrityError as error:
        # A request running in parallel was faster.
        await session.rollback()
        raise ConflictError("Tento termín je už zapísaný.") from error
    # Later months can be paid already, if an older payment was deleted and is recorded again.
    while await payments.is_paid(id, row.next_due):
        row.next_due = next_date(row.next_due, row.due_day)
    await session.commit()
    return transaction


async def reopen_due_date(session: AsyncSession, transaction_id: int) -> None:
    """Offers the due date again when its payment is about to be deleted."""
    payment = await SubscriptionPaymentRepository(session).get(transaction_id)
    if payment is None:
        return
    row = found(
        await SubscriptionRepository(session).get(payment.subscription_id),
        "Opakovaná platba neexistuje.",
    )
    row.next_due = min(row.next_due, on_day(payment.due.year, payment.due.month, row.due_day))
