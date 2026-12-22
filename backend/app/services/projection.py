"""Monthly balance projection starting today, at today's exchange rate.

The pessimistic scenario differs in the income and in the savings deposits it can cover.
Investments keep today's value, their growth is not estimated.
"""

from datetime import date as Date
from fractions import Fraction

from sqlalchemy.ext.asyncio import AsyncSession

from app.dates import add_months
from app.models import Plan
from app.repositories import AccountRepository
from app.schemas.projection import ProjectionPoint
from app.services.exchange_rates import Converter
from app.services.income import deposit_shares, estimate_income, pessimistic_income
from app.services.interest import savings_step
from app.services.investments import portfolio_eur
from app.services.outlook import Outlook


async def project(
    session: AsyncSession, plan: Plan, months: int, today: Date
) -> list[ProjectionPoint]:
    repository = AccountRepository(session)
    accounts = {account.id: account for account in await repository.all()}
    estimate = await estimate_income(session, plan, today)
    converter = await Converter.load(session, (account.currency for account in accounts.values()))
    main = accounts[plan.main_account_id]
    balances = {id: await repository.balance(account, today) for id, account in accounts.items()}

    outlook = await Outlook.load(session, today)
    shares = await deposit_shares(session, today)

    def simulate(income: int, share: Fraction) -> list[dict[int, int]]:
        """Balances by account for today and every following month."""
        deposits = {id: int(row.monthly_deposit * share) for id, row in accounts.items()}
        # Recurring income is already a part of the estimated income.
        monthly = dict.fromkeys(accounts, 0)
        monthly[main.id] = (
            income
            - plan.monthly_expenses
            - sum(
                converter.convert(amount, accounts[id].currency, main.currency)
                for id, amount in deposits.items()
            )
        )
        result = [balances]
        for month in range(1, months + 1):
            result.append(
                {
                    id: savings_step(value, accounts[id], deposits[id])
                    + monthly[id]
                    + outlook.change(accounts[id], month)
                    for id, value in result[-1].items()
                }
            )
        return result

    def total(balances: dict[int, int]) -> int:
        in_accounts = sum(converter.to_eur(v, accounts[id].currency) for id, v in balances.items())
        return in_accounts + (investments or 0)

    investments = await portfolio_eur(session)
    expected = simulate(estimate.amount, shares.expected)
    minimum = pessimistic_income(plan, estimate)
    pessimistic = None
    if minimum is not None and shares.pessimistic is not None:
        pessimistic = simulate(minimum, shares.pessimistic)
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
