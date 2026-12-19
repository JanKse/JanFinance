"""EUR/CZK rate of the European Central Bank via the Frankfurter API (no key).

Only the currency pair is sent out, never amounts or any other data.
"""

from datetime import date as Date
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated
from urllib.request import Request as HttpRequest
from urllib.request import urlopen

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter
from sqlalchemy.orm import Session

from .db import get_session
from .models import Currency, ExchangeRate
from .repositories import RateRepository

URL = "https://api.frankfurter.dev/v2/providers/ecb/rates?base=EUR&quotes=CZK"

router = APIRouter(prefix="/api/rates", tags=["rates"])


class RateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    date: Date
    czk_per_eur: float


class PublishedRate(BaseModel):
    """One item of the API response."""

    date: Date
    rate: float = Field(gt=0, allow_inf_nan=False)


def fetch() -> tuple[Date, float]:
    request = HttpRequest(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=5) as response:
        published = TypeAdapter(list[PublishedRate]).validate_json(response.read())[0]
    return published.date, published.rate


def current_rate(session: Session) -> ExchangeRate:
    """Today's rate, or the last stored one if the API is down."""
    rates = RateRepository(session)
    latest = rates.latest()
    today = Date.today()
    if latest is not None and latest.fetched_on == today:
        return latest
    try:
        published, rate = fetch()
    except (OSError, ValueError, LookupError) as error:
        if latest is None:
            raise HTTPException(
                503, "Kurz EUR/CZK sa nepodarilo stiahnuť a žiadny nie je uložený."
            ) from error
        return latest
    row = rates.save(ExchangeRate(fetched_on=today, date=published, czk_per_eur=rate))
    session.commit()
    return row


class Converter:
    """Converts amounts. The rate is loaded only when needed, i.e. for CZK accounts."""

    def __init__(self, session: Session):
        self.session = session
        self.rate: ExchangeRate | None = None

    def convert(self, amount: int, source: Currency, target: Currency) -> int:
        if source == target:
            return amount
        if self.rate is None:
            self.rate = current_rate(self.session)
        rate = Decimal(str(self.rate.czk_per_eur))
        value = amount / rate if target == Currency.EUR else amount * rate
        return int(value.quantize(Decimal(1), ROUND_HALF_UP))

    def to_eur(self, amount: int, source: Currency) -> int:
        return self.convert(amount, source, Currency.EUR)


@router.get("/eur-czk")
def get_rate(session: Annotated[Session, Depends(get_session)]) -> RateOut:
    return RateOut.model_validate(current_rate(session))
