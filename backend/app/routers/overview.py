from datetime import date as Date

from fastapi import APIRouter

from app.database import SessionDep
from app.schemas.overview import Overview
from app.services.overview import build_overview

router = APIRouter(prefix="/api/overview", tags=["overview"])


@router.get("")
async def get_overview(session: SessionDep) -> Overview:
    return await build_overview(session, Date.today())
