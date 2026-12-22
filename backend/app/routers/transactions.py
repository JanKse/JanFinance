from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Query

from app.database import SessionDep
from app.errors import InvalidError, found
from app.repositories import InterestRepository, TransactionRepository
from app.schemas.transaction import TransactionIn, TransactionOut
from app.services.subscriptions import reopen_due_date
from app.services.transactions import add_transaction, check_accounts

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@router.get("")
async def list_transactions(
    session: SessionDep,
    account_id: int | None = None,
    since: Date | None = None,
    until: Date | None = None,
    limit: Annotated[int, Query(ge=1, le=1000)] = 200,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[TransactionOut]:
    rows = await TransactionRepository(session).search(
        account_id=account_id, since=since, until=until, limit=limit, offset=offset
    )
    return [TransactionOut.model_validate(row) for row in rows]


@router.post("", status_code=201)
async def create_transaction(body: TransactionIn, session: SessionDep) -> TransactionOut:
    transaction = await add_transaction(session, body)
    await session.commit()
    return TransactionOut.model_validate(transaction)


@router.put("/{id}")
async def update_transaction(id: int, body: TransactionIn, session: SessionDep) -> TransactionOut:
    transaction = found(await TransactionRepository(session).get(id), "Transakcia neexistuje.")
    if body.type != transaction.type:
        # A car cost or a subscription may be linked to the expense.
        raise InvalidError("Typ transakcie sa nedá zmeniť, zmaž ju a vytvor novú.")
    if body.account_id != transaction.account_id and await InterestRepository(session).get(id):
        raise InvalidError("Pripísaný úrok sa nedá presunúť na iný účet, zmaž ho.")
    await check_accounts(session, body)
    for name, value in body.model_dump().items():
        setattr(transaction, name, value)
    await session.commit()
    return TransactionOut.model_validate(transaction)


@router.delete("/{id}", status_code=204)
async def delete_transaction(id: int, session: SessionDep) -> None:
    transactions = TransactionRepository(session)
    transaction = found(await transactions.get(id), "Transakcia neexistuje.")
    await reopen_due_date(session, id)
    await transactions.delete(transaction)
    await session.commit()
