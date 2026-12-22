"""Variable monthly income, estimated from the income recorded in the last finished months."""

from datetime import date as Date
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal
from statistics import mean, median
from typing import NamedTuple

from sqlalchemy.ext.asyncio import AsyncSession

from app.dates import add_months
from app.errors import found
from app.models import IncomeMethod, Plan, TransactionType
from app.repositories import (
    AccountRepository,
    PlanRepository,
    SubscriptionRepository,
    TransactionRepository,
)
from app.schemas.projection import IncomeEstimate, IncomeMonth, PlanBody, PlanOut
from app.services.exchange_rates import Converter


class DepositShares(NamedTuple):
    """Part of the planned savings deposits (0 to 1) the income can cover."""

    expected: Decimal
    pessimistic: Decimal | None


def whole(value: Decimal) -> int:
    return int(value.quantize(Decimal(1), ROUND_HALF_UP))


async def estimate_income(session: AsyncSession, plan: Plan, today: Date) -> IncomeEstimate:
    """Interest is left out, the projection calculates it separately."""
    this_month = today.replace(day=1)
    transactions = TransactionRepository(session)
    first = await transactions.first_income_date()
    if first is None or first >= this_month:
        return IncomeEstimate(amount=plan.monthly_income, average=None, median=None, months=[])

    # Months before the first record ever are unknown, later ones without a record had no income.
    month = max(first.replace(day=1), add_months(this_month, -plan.income_months))
    totals = await transactions.monthly_totals(
        TransactionType.prijem, month, this_month - timedelta(days=1), with_interest=False
    )
    accounts = {account.id: account for account in await AccountRepository(session).all()}
    currency = accounts[plan.main_account_id].currency
    used = {accounts[id].currency for month in totals.values() for id in month}
    converter = await Converter.load(session, used | {currency})
    months = []
    while month < this_month:
        amount = sum(
            converter.convert(total, accounts[id].currency, currency)
            for id, total in totals.get(month, {}).items()
        )
        months.append(IncomeMonth(month=month, amount=amount))
        month = add_months(month, 1)
    amounts = [Decimal(row.amount) for row in months]
    average, middle = whole(mean(amounts)), whole(median(amounts))
    return IncomeEstimate(
        amount=middle if plan.income_method == IncomeMethod.median else average,
        average=average,
        median=middle,
        months=months,
    )


def pessimistic_income(plan: Plan, estimate: IncomeEstimate) -> int | None:
    """Never better than the estimate."""
    return None if plan.minimum_income is None else min(plan.minimum_income, estimate.amount)


async def plan_out(session: AsyncSession, plan: Plan, today: Date) -> PlanOut:
    return PlanOut(
        **PlanBody.model_validate(plan).model_dump(),
        income=await estimate_income(session, plan, today),
    )


async def deposit_shares(session: AsyncSession, today: Date) -> DepositShares:
    """Deposits are limited to what is left after regular expenses and subscriptions."""
    plan = await PlanRepository(session).current()
    if plan is None:
        return DepositShares(Decimal(1), None)
    accounts = {account.id: account for account in await AccountRepository(session).all()}
    main = found(accounts.get(plan.main_account_id), "Účet neexistuje.")
    subscriptions = await SubscriptionRepository(session).active_expenses()
    converter = await Converter.load(session, (account.currency for account in accounts.values()))
    expenses = plan.monthly_expenses + sum(
        converter.convert(row.amount, accounts[row.account_id].currency, main.currency)
        for row in subscriptions
    )
    deposits = sum(
        converter.convert(account.monthly_deposit, account.currency, main.currency)
        for account in accounts.values()
    )

    def share(income: int) -> Decimal:
        left = max(income - expenses, 0)
        return Decimal(1) if left >= deposits else Decimal(left) / deposits

    estimate = await estimate_income(session, plan, today)
    minimum = pessimistic_income(plan, estimate)
    income_known = bool(estimate.months) or plan.monthly_income > 0
    return DepositShares(
        expected=share(estimate.amount) if income_known else Decimal(1),
        pessimistic=None if minimum is None else share(minimum),
    )
