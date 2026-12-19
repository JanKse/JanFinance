from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import InvalidError, found
from app.models import Transaction
from app.repositories import AccountRepository, TransactionRepository
from app.schemas.transaction import TransactionIn


async def check_accounts(session: AsyncSession, body: TransactionIn) -> None:
    accounts = AccountRepository(session)
    currencies = set()
    for account_id in filter(None, (body.account_id, body.to_account_id)):
        account = found(await accounts.get(account_id), "Účet neexistuje.")
        if body.date < account.opened_on:
            raise InvalidError(f"Dátum je pred založením účtu {account.name}.")
        currencies.add(account.currency)
    if len(currencies) == 2 and body.to_amount is None:
        raise InvalidError("Prevod medzi menami potrebuje aj pripísanú sumu.")
    if len(currencies) == 1 and body.to_amount is not None:
        raise InvalidError("Pripísanú sumu má len prevod medzi menami.")


async def add_transaction(session: AsyncSession, body: TransactionIn) -> Transaction:
    """Adds a transaction without committing, so the caller can save it with its link."""
    await check_accounts(session, body)
    return await TransactionRepository(session).add(Transaction(**body.model_dump()))
