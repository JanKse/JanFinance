from fastapi import APIRouter

from app.database import SessionDep
from app.schemas.investments import Investments
from app.services.investments import build_investments, sync

router = APIRouter(prefix="/api/investments", tags=["investments"])


@router.get("")
async def get_investments(session: SessionDep) -> Investments:
    """Stored data only, it never waits for IBKR."""
    return await build_investments(session)


@router.post("/refresh")
async def refresh_investments(session: SessionDep) -> Investments:
    """Downloads the portfolio now. IBKR can take over a minute to prepare it."""
    await sync(session)
    return await build_investments(session)
