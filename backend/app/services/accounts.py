from datetime import date as Date

from sqlalchemy.orm import Session

from app.models import Account
from app.repositories import AccountRepository
from app.schemas.account import AccountIn, AccountOut


def account_out(session: Session, account: Account, as_of: Date | None = None) -> AccountOut:
    fields = {name: getattr(account, name) for name in AccountIn.model_fields}
    balance = AccountRepository(session).balance(account, as_of or Date.today())
    return AccountOut(id=account.id, balance=balance, **fields)
