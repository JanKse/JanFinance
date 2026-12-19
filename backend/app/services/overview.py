"""Overall summary in euros. Other currencies are converted at today's rates."""

from datetime import date as Date

from sqlalchemy.ext.asyncio import AsyncSession

from app.dates import month_end
from app.models import Currency, SubscriptionType, TransactionType
from app.repositories import AccountRepository, SubscriptionRepository, TransactionRepository
from app.schemas.overview import AccountOverview, Overview, PendingInterest
from app.schemas.rate import RateOut
from app.services.accounts import account_out
from app.services.exchange_rates import Converter
from app.services.goals import all_goals
from app.services.interest import pending_interest
from app.services.investments import portfolio_eur
from app.services.subscriptions import subscription_out


async def build_overview(session: AsyncSession, today: Date) -> Overview:
    rows = await AccountRepository(session).all()
    currencies = {row.id: row.currency for row in rows}
    converter = await Converter.load(session, currencies.values())

    accounts = []
    for row in rows:
        out = await account_out(session, row, today)
        accounts.append(
            AccountOverview(
                **out.model_dump(), balance_eur=converter.to_eur(out.balance, row.currency)
            )
        )

    async def month_total(type: TransactionType, *, car_only: bool = False) -> int:
        sums = await TransactionRepository(session).totals(
            type, today.replace(day=1), month_end(today), car_only=car_only
        )
        return sum(converter.to_eur(amount, currencies[id]) for id, amount in sums.items())

    investments = await portfolio_eur(session)
    czk = converter.rates.get(Currency.CZK)
    subscriptions = await SubscriptionRepository(session).all(active_only=True)
    return Overview(
        total_eur=sum(account.balance_eur for account in accounts) + (investments or 0),
        investments_eur=investments,
        accounts=accounts,
        month_income_eur=await month_total(TransactionType.prijem),
        month_expenses_eur=await month_total(TransactionType.vydavok),
        month_car_eur=await month_total(TransactionType.vydavok, car_only=True),
        subscriptions_eur=sum(
            converter.to_eur(row.amount, currencies[row.account_id])
            for row in subscriptions
            if row.type == SubscriptionType.vydavok
        ),
        due_subscriptions=[subscription_out(row) for row in subscriptions if row.next_due <= today],
        pending_interest=[
            PendingInterest(account_id=row.id, **interest.model_dump())
            for row in rows
            for interest in await pending_interest(session, row, today)
        ],
        goals=await all_goals(session),
        rate=RateOut(date=czk.date, czk_per_eur=czk.per_eur) if czk else None,
    )
