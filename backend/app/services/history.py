"""Development by month in euros. Every month uses today's exchange rates."""

from datetime import date as Date

from sqlalchemy.ext.asyncio import AsyncSession

from app.dates import add_months, month_end
from app.models import TransactionType
from app.repositories import AccountRepository, PortfolioRepository, TransactionRepository
from app.schemas.history import HistoryPoint
from app.services.exchange_rates import Converter


async def build_history(session: AsyncSession, months: int, today: Date) -> list[HistoryPoint]:
    accounts = await AccountRepository(session).all()
    if not accounts:
        return []
    this_month = today.replace(day=1)
    oldest = min(account.opened_on for account in accounts).replace(day=1)
    month = min(max(oldest, add_months(this_month, 1 - months)), this_month)

    transactions = TransactionRepository(session)
    currencies = {account.id: account.currency for account in accounts}
    portfolio = await PortfolioRepository(session).history()
    converter = await Converter.load(
        session, [*currencies.values(), *(value.currency for value in portfolio)]
    )
    changes = {account.id: await transactions.daily_changes(account.id) for account in accounts}
    period = month, month_end(today)
    income = await transactions.monthly_totals(TransactionType.prijem, *period)
    expenses = await transactions.monthly_totals(TransactionType.vydavok, *period)
    car = await transactions.monthly_totals(TransactionType.vydavok, *period, car_only=True)

    def month_eur(totals: dict[Date, dict[int, int]]) -> int:
        return sum(
            converter.to_eur(amount, currencies[id]) for id, amount in totals.get(month, {}).items()
        )

    points = []
    while month <= this_month:
        # The last point matches the overview, which counts every account.
        day = today if month == this_month else month_end(month)
        balances = {
            account.id: account.opening
            + sum(amount for date, amount in changes[account.id].items() if date <= day)
            for account in accounts
            if account.opened_on <= day or month == this_month
        }
        value = next((value for value in reversed(portfolio) if value.date <= day), None)
        investments = converter.to_eur(value.total, value.currency) if value else None
        points.append(
            HistoryPoint(
                month=month,
                date=day,
                total_eur=sum(
                    converter.to_eur(balance, currencies[id]) for id, balance in balances.items()
                )
                + (investments or 0),
                balances=balances,
                investments_eur=investments,
                income_eur=month_eur(income),
                expenses_eur=month_eur(expenses),
                car_eur=month_eur(car),
            )
        )
        month = add_months(month, 1)
    return points
