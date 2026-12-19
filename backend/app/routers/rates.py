from fastapi import APIRouter

from app.database import SessionDep
from app.schemas.rate import RateOut
from app.services.exchange_rates import current_rate

router = APIRouter(prefix="/api/rates", tags=["rates"])


@router.get("/eur-czk")
async def get_rate(session: SessionDep) -> RateOut:
    return RateOut.model_validate(await current_rate(session))
