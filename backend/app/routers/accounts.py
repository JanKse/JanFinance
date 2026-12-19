from datetime import date as Date

from fastapi import APIRouter
from sqlalchemy.exc import IntegrityError

from app.database import SessionDep
from app.errors import ConflictError, InvalidError, found
from app.models import Account
from app.repositories import AccountRepository
from app.schemas.account import AccountIn, AccountOut
from app.services.accounts import account_out

router = APIRouter(prefix="/api/accounts", tags=["accounts"])


@router.get("")
def list_accounts(session: SessionDep, as_of: Date | None = None) -> list[AccountOut]:
    return [account_out(session, account, as_of) for account in AccountRepository(session).all()]


@router.post("", status_code=201)
def create_account(body: AccountIn, session: SessionDep) -> AccountOut:
    account = AccountRepository(session).add(Account(**body.model_dump()))
    session.commit()
    return account_out(session, account)


@router.put("/{id}")
def update_account(id: int, body: AccountIn, session: SessionDep) -> AccountOut:
    accounts = AccountRepository(session)
    account = found(accounts.get(id), "Účet neexistuje.")
    if body.currency != account.currency:
        raise InvalidError("Mena účtu sa nedá zmeniť, založ nový účet.")
    first = accounts.first_transaction_date(id)
    if first is not None and body.opened_on > first:
        raise InvalidError("Účet má transakcie staršie ako nový dátum založenia.")
    for name, value in body.model_dump().items():
        setattr(account, name, value)
    session.commit()
    return account_out(session, account)


@router.delete("/{id}", status_code=204)
def delete_account(id: int, session: SessionDep) -> None:
    accounts = AccountRepository(session)
    account = found(accounts.get(id), "Účet neexistuje.")
    accounts.delete(account)
    try:
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise ConflictError(
            "Účet sa používa, najprv zmaž alebo presuň naviazané záznamy."
        ) from error
