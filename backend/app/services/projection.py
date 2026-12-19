"""Monthly balance projection starting today, at today's exchange rate.

The pessimistic scenario differs only in the income. Investments keep
today's value, their growth is not estimated."""

from datetime import date as Date

from sqlalchemy.ext.asyncio import AsyncSession

from app.dates import add_months
from app.models import Plan
from app.repositories import AccountRepository, SubscriptionRepository
from app.schemas.projection import ProjectionPoint
from app.services.exchange_rates import Converter
from app.services.income import estimate_income, pessimistic_income
from app.services.interest import savings_step
from app.services.investments import portfolio_eur


async def project(
    session: AsyncSession, plan: Plan, months: int, today: Date
) -> list[ProjectionPoint]:
    repository = AccountRepository(session)
    accounts = {account.id: account for account in await repository.all()}
    estimate = await estimate_income(session, plan, today)
    converter = await Converter.load(session, (account.currency for account in accounts.values()))
    main = accounts[plan.main_account_id]
    balances = {id: await repository.balance(account, today) for id, account in accounts.items()}

    # Fixed monthly changes except interest and deposits, which savings_step handles.
    monthly = dict.fromkeys(accounts, 0)
    monthly[main.id] -= plan.monthly_expenses
    # Recurring income is already a part of the estimated income.
    for subscription in await SubscriptionRepository(session).active_expenses():
        monthly[subscription.account_id] -= subscription.amount
    for account in accounts.values():
        monthly[main.id] -= converter.convert(
            account.monthly_deposit, account.currency, main.currency
        )

    def simulate(income: int) -> list[dict[int, int]]:
        """Balances by account for today and every following month."""
        change = {**monthly, main.id: monthly[main.id] + income}
        result = [balances]
        for _ in range(months):
            result.append(
                {
                    id: savings_step(value, accounts[id]) + change[id]
                    for id, value in result[-1].items()
                }
            )
        return result

    def total(balances: dict[int, int]) -> int:
        in_accounts = sum(converter.to_eur(v, accounts[id].currency) for id, v in balances.items())
        return in_accounts + (investments or 0)

    investments = await portfolio_eur(session)
    expected = simulate(estimate.amount)
    minimum = pessimistic_income(plan, estimate)
    pessimistic = None if minimum is None else simulate(minimum)
    return [
        ProjectionPoint(
            date=add_months(today, month),
            total_eur=total(point),
            pessimistic_total_eur=None if pessimistic is None else total(pessimistic[month]),
            investments_eur=investments,
            balances=point,
        )
        for month, point in enumerate(expected)
    ]
