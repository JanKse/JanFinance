"""EUR/CZK rate of the European Central Bank via the Frankfurter API (no key).

Only the currency pair is sent out, never amounts or any other data.
"""

import asyncio
from collections.abc import Iterable
from datetime import date as Date
from decimal import ROUND_HALF_UP, Decimal
from urllib.request import Request as HttpRequest
from urllib.request import urlopen

from pydantic import TypeAdapter
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import UnavailableError
from app.models import Currency, ExchangeRate
from app.repositories import RateRepository
from app.schemas.rate import PublishedRate

URL = "https://api.frankfurter.dev/v2/providers/ecb/rates?base=EUR&quotes=CZK"


def fetch() -> tuple[Date, float]:
    request = HttpRequest(URL, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=5) as response:
        published = TypeAdapter(list[PublishedRate]).validate_json(response.read())[0]
    return published.date, published.rate


async def current_rate(session: AsyncSession) -> ExchangeRate:
    """Today's rate, or the last stored one if the API is down."""
    rates = RateRepository(session)
    latest = await rates.latest()
    today = Date.today()
    if latest is not None and latest.fetched_on == today:
        return latest
    try:
        published, rate = await asyncio.to_thread(fetch)
    except (OSError, ValueError, LookupError) as error:
        if latest is None:
            raise UnavailableError(
                "Kurz EUR/CZK sa nepodarilo stiahnuť a žiadny nie je uložený."
            ) from error
        return latest
    row = await rates.save(ExchangeRate(fetched_on=today, date=published, czk_per_eur=rate))
    await session.commit()
    return row


class Converter:
    """Converts amounts between the currencies it was loaded for."""

    def __init__(self, rate: ExchangeRate | None):
        self.rate = rate

    @classmethod
    async def load(cls, session: AsyncSession, currencies: Iterable[Currency]) -> "Converter":
        """Loads the rate only when needed, i.e. when something is not in euros."""
        needed = any(currency != Currency.EUR for currency in currencies)
        return cls(await current_rate(session) if needed else None)

    def convert(self, amount: int, source: Currency, target: Currency) -> int:
        if source == target:
            return amount
        if self.rate is None:
            raise ValueError("The rate was not loaded.")
        rate = Decimal(str(self.rate.czk_per_eur))
        value = amount / rate if target == Currency.EUR else amount * rate
        return int(value.quantize(Decimal(1), ROUND_HALF_UP))

    def to_eur(self, amount: int, source: Currency) -> int:
        return self.convert(amount, source, Currency.EUR)
