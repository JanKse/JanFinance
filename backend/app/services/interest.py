"""Interest: calculated daily from the closing balance, credited monthly after tax.

The app only suggests it. It is recorded once confirmed, with a corrected amount if needed.
"""

from collections import defaultdict
from datetime import date as Date
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.dates import add_months, month_end
from app.errors import ConflictError, InvalidError, found
from app.models import Account, AccountKind, InterestPosting, Transaction, TransactionType
from app.repositories import (
    AccountRateRepository,
    AccountRepository,
    InterestRepository,
    TransactionRepository,
)
from app.schemas.interest import InterestIn, InterestMonth, InterestOut
from app.schemas.transaction import TransactionIn
from app.services.income import deposit_shares
from app.services.outlook import Outlook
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
    rates = await AccountRateRepository(session).for_account(account.id)
    if account.kind != AccountKind.sporiaci or not any(row.rate for row in rates):
        return []
    posted = await InterestRepository(session).posted_months(account.id)
    changes = await TransactionRepository(session).daily_changes(account.id)
    result = []
    balance, day = account.opening, account.opened_on
    while (end := month_end(day)) < today:
        month = day.replace(day=1)
        totals: dict[float, int] = defaultdict(int)  # sums of daily balances by rate
        while day <= end:
            balance += changes.get(day, 0)
            while len(rates) > 1 and rates[1].since <= day:
                rates.pop(0)
            totals[rates[0].rate] += max(balance, 0)
            day += timedelta(days=1)
        if month in posted:
            continue
        interest = sum(
            (total * (Decimal(str(rate)) / 100 / 365) for rate, total in totals.items()), Decimal(0)
        )
        # The tax is withheld when the interest is credited, at the end of the month.
        gross, tax, net = after_tax(interest, rates[0].tax_rate)
        if net > 0:
            result.append(InterestOut(month=month, gross=gross, tax=tax, net=net))
            balance += net  # the next month earns interest on this suggestion too
    return result


def monthly_interest(balance: int, account: Account) -> tuple[int, int, int]:
    """Average monthly interest: gross, tax and net."""
    gross = max(balance, 0) * Decimal(str(account.rate)) / 100 / 12
    return after_tax(gross, account.tax_rate)


def savings_step(balance: int, account: Account, deposit: int) -> int:
    """Balance a month later: average net interest plus the deposit."""
    return balance + monthly_interest(balance, account)[2] + deposit


async def project_interest(
    session: AsyncSession, account: Account, months: int, today: Date
) -> list[InterestMonth]:
    """The same steps as in the overall projection, starting with the current month."""
    if account.kind != AccountKind.sporiaci:
        raise InvalidError("Úroky sa dajú odhadnúť iba pre sporiaci účet.")
    if account.rate == 0 and account.monthly_deposit == 0:
        return []
    balance = await AccountRepository(session).balance(account, today)
    shares, outlook = await deposit_shares(session, today), await Outlook.load(session, today)
    deposit = int(account.monthly_deposit * shares.expected)
    result = []
    for count in range(months):
        gross, tax, net = monthly_interest(balance, account)
        balance = savings_step(balance, account, deposit) + outlook.change(account, count + 1)
        result.append(
            InterestMonth(
                month=add_months(today.replace(day=1), count),
                deposit=deposit,
                gross=gross,
                tax=tax,
                net=net,
                balance=balance,
            )
        )
    return result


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
