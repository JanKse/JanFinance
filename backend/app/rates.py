"""EUR/CZK rate of the European Central Bank via the Frankfurter API (no key).

Only the currency pair is sent out, never amounts or any other data.
"""

import json
from datetime import date as Date
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated
from urllib.request import Request as HttpRequest
from urllib.request import urlopen

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Mapped, Session, mapped_column

from .accounts import Currency
from .db import Base, get_session

URL = "https://api.frankfurter.dev/v2/providers/ecb/rates?base=EUR&quotes=CZK"

router = APIRouter(prefix="/api/rates", tags=["rates"])


class ExchangeRate(Base):
    """One row per fetch day, so that the API is called at most once a day."""

    __tablename__ = "exchange_rates"

    fetched_on: Mapped[Date] = mapped_column(primary_key=True)
    date: Mapped[Date]
    czk_per_eur: Mapped[float]


class RateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    date: Date
    czk_per_eur: float


def fetch() -> tuple[Date, float]:
    request = HttpRequest(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=5) as response:
        row = json.load(response)[0]
    rate = float(row["rate"])
    if rate <= 0:
        raise ValueError("Neplatný kurz")
    return Date.fromisoformat(row["date"]), rate


def current_rate(session: Session) -> ExchangeRate:
    """Today's rate, or the last stored one if the API is down."""
    latest = session.scalar(select(ExchangeRate).order_by(ExchangeRate.fetched_on.desc()).limit(1))
    today = Date.today()
    if latest is not None and latest.fetched_on == today:
        return latest
    try:
        published, rate = fetch()
    except (OSError, ValueError, LookupError, TypeError):
        if latest is None:
            raise HTTPException(503, "Kurz EUR/CZK sa nepodarilo stiahnuť a žiadny nie je uložený.")
        return latest
    row = session.merge(ExchangeRate(fetched_on=today, date=published, czk_per_eur=rate))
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
    return current_rate(session)
