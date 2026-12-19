from datetime import date as Date

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Account
from app.repositories import AccountRepository
from app.schemas.account import AccountIn, AccountOut


async def account_out(
    session: AsyncSession, account: Account, as_of: Date | None = None
) -> AccountOut:
    fields = {name: getattr(account, name) for name in AccountIn.model_fields}
    balance = await AccountRepository(session).balance(account, as_of or Date.today())
    return AccountOut(id=account.id, balance=balance, **fields)
