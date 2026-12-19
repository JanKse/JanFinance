from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Query

from app.database import SessionDep
from app.errors import found
from app.repositories import AccountRepository
from app.schemas.interest import InterestIn, InterestMonth, InterestOut
from app.schemas.transaction import TransactionOut
from app.services.interest import credit_interest, pending_interest, project_interest

router = APIRouter(prefix="/api/accounts/{id}/interest", tags=["interest"])


@router.get("")
async def list_pending(id: int, session: SessionDep) -> list[InterestOut]:
    account = found(await AccountRepository(session).get(id), "Účet neexistuje.")
    return await pending_interest(session, account, Date.today())


@router.get("/projection")
async def get_interest_projection(
    id: int, session: SessionDep, months: Annotated[int, Query(ge=1, le=120)] = 12
) -> list[InterestMonth]:
    """Expected interest by month, the current one first. Empty without a rate and deposits."""
    account = found(await AccountRepository(session).get(id), "Účet neexistuje.")
    return await project_interest(session, account, months, Date.today())


@router.post("", status_code=201)
async def post_interest(id: int, body: InterestIn, session: SessionDep) -> TransactionOut:
    return TransactionOut.model_validate(await credit_interest(session, id, body))
