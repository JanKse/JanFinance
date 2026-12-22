"""Euro rates of the European Central Bank via the Frankfurter API (no key).

Only the currency code is sent out, never amounts or any other data.
"""

import asyncio
import logging
import time
from collections.abc import Iterable
from datetime import date as Date
from decimal import ROUND_HALF_UP, Decimal
from http.client import HTTPException
from urllib.request import Request as HttpRequest
from urllib.request import urlopen

from pydantic import TypeAdapter
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import UnavailableError
from app.models import Currency, ExchangeRate
from app.repositories import RateRepository
from app.schemas.rate import PublishedRate

URL = "https://api.frankfurter.dev/v2/providers/ecb/rates?base=EUR&quotes="

# The limit of urlopen is for every read, a slow response could take much longer.
TIMEOUT = 8
# After a failure the stored rate is used for a while, so that not every request waits.
RETRY_AFTER = 600
failed_at: dict[str, float] = {}

logger = logging.getLogger(__name__)


def fetch(currency: str) -> tuple[Date, float]:
    request = HttpRequest(URL + currency, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=5) as response:
        published = TypeAdapter(list[PublishedRate]).validate_json(response.read())[0]
    return published.date, published.rate


async def current_rate(session: AsyncSession, currency: str) -> ExchangeRate:
    """Today's rate, or the last stored one if the API is down."""
    rates = RateRepository(session)
    latest = await rates.latest(currency)
    today = Date.today()
    if latest is not None and latest.fetched_on == today:
        return latest
    failed = failed_at.get(currency)
    if latest is not None and failed is not None and time.monotonic() - failed < RETRY_AFTER:
        return latest
    try:
        published, rate = await asyncio.wait_for(asyncio.to_thread(fetch, currency), TIMEOUT)
    except (OSError, HTTPException, ValueError, LookupError) as error:
        failed_at[currency] = time.monotonic()
        if latest is None:
            raise UnavailableError(
                f"Kurz EUR/{currency} sa nepodarilo stiahnuť a žiadny nie je uložený."
            ) from error
        logger.warning(
            "EUR/%s rate not downloaded (%s), using the one from %s",
            currency,
            type(error).__name__,
            latest.date,
        )
        return latest
    failed_at.pop(currency, None)
    row = await rates.save(
        ExchangeRate(currency=currency, fetched_on=today, date=published, per_eur=rate)
    )
    await session.commit()
    logger.info("EUR/%s rate downloaded, published on %s", currency, published)
    return row


class Converter:
    """Converts amounts between the currencies it was loaded for."""

    def __init__(self, rates: dict[str, ExchangeRate]):
        self.rates = rates

    @classmethod
    async def load(cls, session: AsyncSession, currencies: Iterable[str]) -> "Converter":
        """Loads only the rates that are needed, none when everything is in euros."""
        needed = sorted(set(currencies) - {Currency.EUR})
        return cls({currency: await current_rate(session, currency) for currency in needed})

    def convert(self, amount: int, source: str, target: str) -> int:
        if source == target:
            return amount
        value = amount * self.per_eur(target) / self.per_eur(source)
        return int(value.quantize(Decimal(1), ROUND_HALF_UP))

    def per_eur(self, currency: str) -> Decimal:
        if currency == Currency.EUR:
            return Decimal(1)
        return Decimal(str(self.rates[currency].per_eur))

    def to_eur(self, amount: int, source: str) -> int:
        return self.convert(amount, source, Currency.EUR)
