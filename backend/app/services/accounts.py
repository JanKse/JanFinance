from datetime import date as Date

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import ConflictError, InvalidError, found
from app.models import Account, AccountKind
from app.repositories import (
    AccountRateRepository,
    AccountRepository,
    GoalRepository,
    PlanRepository,
    SubscriptionRepository,
)
from app.schemas.account import AccountIn, AccountOut, AccountUpdate


async def account_out(
    session: AsyncSession, account: Account, as_of: Date | None = None
) -> AccountOut:
    fields = {name: getattr(account, name) for name in AccountIn.model_fields}
    balance = await AccountRepository(session).balance(account, as_of or Date.today())
    return AccountOut(id=account.id, balance=balance, **fields)


async def create_account(session: AsyncSession, body: AccountIn) -> Account:
    account = await AccountRepository(session).add(Account(**body.model_dump()))
    await AccountRateRepository(session).change(
        account.id, account.opened_on, account.rate, account.tax_rate
    )
    await session.commit()
    return account


async def update_account(session: AsyncSession, id: int, body: AccountUpdate) -> Account:
    accounts = AccountRepository(session)
    account = found(await accounts.get(id), "Účet neexistuje.")
    if body.currency != account.currency:
        raise InvalidError("Mena účtu sa nedá zmeniť, založ nový účet.")
    if body.kind != account.kind:
        await check_kind(session, account, body.kind)
    first = await accounts.first_transaction_date(id)
    if first is not None and body.opened_on > first:
        raise InvalidError("Účet má transakcie staršie ako nový dátum založenia.")
    today = Date.today()
    if body.rate_since is not None and body.rate_since > today:
        raise InvalidError("Zmena úroku nemôže platiť až od budúceho dňa.")
    if (body.rate, body.tax_rate) != (account.rate, account.tax_rate):
        since = max(body.rate_since or today, body.opened_on)
        assert body.tax_rate is not None  # filled in by the schema
        await AccountRateRepository(session).change(id, since, body.rate, body.tax_rate)
    for name, value in body.model_dump(exclude={"rate_since"}).items():
        setattr(account, name, value)
    await session.commit()
    return account


async def check_kind(session: AsyncSession, account: Account, kind: AccountKind) -> None:
    """A goal needs a savings account, the main account of the plan must not be one."""
    if account.kind == AccountKind.sporiaci:
        if account.id in {goal.account_id for goal in await GoalRepository(session).all()}:
            raise ConflictError("Účet patrí cieľu, preto musí ostať sporiaci. Najprv zmeň cieľ.")
    elif kind == AccountKind.sporiaci:
        plan = await PlanRepository(session).current()
        if plan is not None and plan.main_account_id == account.id:
            raise ConflictError("Hlavný účet plánu nemôže byť sporiaci. Najprv zmeň plán.")


async def delete_account(session: AsyncSession, id: int) -> None:
    accounts = AccountRepository(session)
    account = found(await accounts.get(id), "Účet neexistuje.")
    plan = await PlanRepository(session).current()
    used = {
        "transakcie": await accounts.first_transaction_date(id) is not None,
        "opakované platby": any(
            row.account_id == id for row in await SubscriptionRepository(session).all()
        ),
        "cieľ": any(row.account_id == id for row in await GoalRepository(session).all()),
        "plán v Projekcii": plan is not None and plan.main_account_id == id,
    }
    if any(used.values()):
        names = ", ".join(name for name, is_used in used.items() if is_used)
        raise ConflictError(
            f"Účet sa ešte používa ({names}). Najprv tieto záznamy zmeň alebo zmaž."
        )
    await accounts.delete(account)
    await session.commit()
