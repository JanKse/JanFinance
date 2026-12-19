"""Interest: calculated daily from the closing balance, credited monthly after tax.

The app only suggests it. It is recorded once confirmed, with a corrected amount if needed.
"""

from datetime import date as Date
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.dates import month_end
from app.errors import ConflictError, found
from app.models import Account, AccountKind, InterestPosting, Transaction, TransactionType
from app.repositories import AccountRepository, InterestRepository, TransactionRepository
from app.schemas.interest import InterestIn, InterestOut
from app.schemas.transaction import TransactionIn
from app.services.transactions import add_transaction


def cents(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), ROUND_HALF_UP))


def after_tax(gross: Decimal, tax_rate: float) -> tuple[int, int, int]:
    """Gross interest, tax and net interest in whole minor units."""
    total = cents(gross)
    tax = cents(total * Decimal(str(tax_rate)) / 100)
    return total, tax, total - tax


async def pending_interest(
    session: AsyncSession, account: Account, today: Date
) -> list[InterestOut]:
    """Suggestions for finished months not credited yet, oldest first."""
    if account.kind != AccountKind.sporiaci or account.rate == 0:
        return []
    posted = await InterestRepository(session).posted_months(account.id)
    changes = await TransactionRepository(session).daily_changes(account.id)
    daily_rate = Decimal(str(account.rate)) / 100 / 365
    result = []
    balance, day = account.opening, account.opened_on
    while (end := month_end(day)) < today:
        month, total = day.replace(day=1), 0
        while day <= end:
            balance += changes.get(day, 0)
            total += max(balance, 0)
            day += timedelta(days=1)
        if month in posted:
            continue
        gross, tax, net = after_tax(total * daily_rate, account.tax_rate)
        if net > 0:
            result.append(InterestOut(month=month, gross=gross, tax=tax, net=net))
            balance += net  # the next month earns interest on this suggestion too
    return result


def savings_step(balance: int, account: Account) -> int:
    """Balance a month later: average monthly interest after tax plus the planned deposit."""
    gross = max(balance, 0) * Decimal(str(account.rate)) / 100 / 12
    return balance + after_tax(gross, account.tax_rate)[2] + account.monthly_deposit


async def credit_interest(session: AsyncSession, id: int, body: InterestIn) -> Transaction:
    account = found(await AccountRepository(session).get(id), "Účet neexistuje.")
    month = body.month.replace(day=1)
    pending = {row.month: row for row in await pending_interest(session, account, Date.today())}
    if month not in pending:
        raise ConflictError("Za tento mesiac nie je čo pripísať.")
    transaction = await add_transaction(
        session,
        TransactionIn(
            date=month_end(month),
            type=TransactionType.prijem,
            amount=body.net or pending[month].net,
            account_id=id,
            category="Úrok",
            note=f"Úrok {month:%m/%Y}",
        ),
    )
    await InterestRepository(session).add(
        InterestPosting(transaction_id=transaction.id, account_id=id, month=month)
    )
    await session.commit()
    return transaction
