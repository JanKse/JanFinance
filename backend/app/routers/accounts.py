from datetime import date as Date

from fastapi import APIRouter

from app.database import SessionDep
from app.repositories import AccountRepository
from app.schemas.account import AccountIn, AccountOut, AccountUpdate
from app.services import accounts as service
from app.services.accounts import account_out

router = APIRouter(prefix="/api/accounts", tags=["accounts"])


@router.get("")
async def list_accounts(session: SessionDep, as_of: Date | None = None) -> list[AccountOut]:
    return [
        await account_out(session, account, as_of)
        for account in await AccountRepository(session).all()
    ]


@router.post("", status_code=201)
async def create_account(body: AccountIn, session: SessionDep) -> AccountOut:
    return await account_out(session, await service.create_account(session, body))


@router.put("/{id}")
async def update_account(id: int, body: AccountUpdate, session: SessionDep) -> AccountOut:
    return await account_out(session, await service.update_account(session, id, body))


@router.delete("/{id}", status_code=204)
async def delete_account(id: int, session: SessionDep) -> None:
    await service.delete_account(session, id)
