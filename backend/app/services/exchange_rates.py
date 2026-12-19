"""EUR/CZK rate of the European Central Bank via the Frankfurter API (no key).

Only the currency pair is sent out, never amounts or any other data.
"""

from datetime import date as Date
from decimal import ROUND_HALF_UP, Decimal
from urllib.request import Request as HttpRequest
from urllib.request import urlopen

from pydantic import TypeAdapter
from sqlalchemy.orm import Session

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
            raise UnavailableError(
                "Kurz EUR/CZK sa nepodarilo stiahnuť a žiadny nie je uložený."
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
