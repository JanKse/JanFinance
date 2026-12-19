"""Monthly balance projection starting today, at today's exchange rate."""

from datetime import date as Date

from sqlalchemy.ext.asyncio import AsyncSession

from app.dates import add_months
from app.models import Plan
from app.repositories import AccountRepository, SubscriptionRepository
from app.schemas.projection import ProjectionPoint
from app.services.exchange_rates import Converter
from app.services.interest import savings_step


async def project(
    session: AsyncSession, plan: Plan, months: int, today: Date
) -> list[ProjectionPoint]:
    repository = AccountRepository(session)
    accounts = {account.id: account for account in await repository.all()}
    converter = await Converter.load(session, (account.currency for account in accounts.values()))
    main = accounts[plan.main_account_id]
    balances = {id: await repository.balance(account, today) for id, account in accounts.items()}

    # Fixed monthly changes except interest and deposits, which savings_step handles.
    monthly = dict.fromkeys(accounts, 0)
    monthly[main.id] += plan.monthly_income - plan.monthly_expenses
    for subscription in await SubscriptionRepository(session).all(active_only=True):
        monthly[subscription.account_id] -= subscription.amount
    for account in accounts.values():
        monthly[main.id] -= converter.convert(
            account.monthly_deposit, account.currency, main.currency
        )

    points = []
    for month in range(months + 1):
        if month:
            balances = {
                id: savings_step(value, accounts[id]) + monthly[id]
                for id, value in balances.items()
            }
        total = sum(converter.to_eur(v, accounts[id].currency) for id, v in balances.items())
        points.append(
            ProjectionPoint(date=add_months(today, month), total_eur=total, balances=balances)
        )
    return points
