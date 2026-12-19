from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Query

from app.database import SessionDep
from app.schemas.history import HistoryPoint
from app.services.history import build_history

router = APIRouter(prefix="/api/history", tags=["history"])


@router.get("")
async def get_history(
    session: SessionDep, months: Annotated[int, Query(ge=1, le=120)] = 12
) -> list[HistoryPoint]:
    """Oldest month first, at most since the first account was opened."""
    return await build_history(session, months, Date.today())
