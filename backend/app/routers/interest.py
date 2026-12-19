from datetime import date as Date

from fastapi import APIRouter

from app.database import SessionDep
from app.errors import found
from app.repositories import AccountRepository
from app.schemas.interest import InterestIn, InterestOut
from app.schemas.transaction import TransactionOut
from app.services.interest import credit_interest, pending_interest

router = APIRouter(prefix="/api/accounts/{id}/interest", tags=["interest"])


@router.get("")
async def list_pending(id: int, session: SessionDep) -> list[InterestOut]:
    account = found(await AccountRepository(session).get(id), "Účet neexistuje.")
    return await pending_interest(session, account, Date.today())


@router.post("", status_code=201)
async def post_interest(id: int, body: InterestIn, session: SessionDep) -> TransactionOut:
    return TransactionOut.model_validate(await credit_interest(session, id, body))
