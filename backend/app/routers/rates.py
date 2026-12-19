from fastapi import APIRouter

from app.database import SessionDep
from app.models import Currency
from app.schemas.rate import RateOut
from app.services.exchange_rates import current_rate

router = APIRouter(prefix="/api/rates", tags=["rates"])


@router.get("/eur-czk")
async def get_rate(session: SessionDep) -> RateOut:
    rate = await current_rate(session, Currency.CZK)
    return RateOut(date=rate.date, czk_per_eur=rate.per_eur)
