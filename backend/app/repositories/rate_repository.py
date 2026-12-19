from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ExchangeRate


class RateRepository:
    def __init__(self, session: Session):
        self.session = session

    def latest(self) -> ExchangeRate | None:
        query = select(ExchangeRate).order_by(ExchangeRate.fetched_on.desc()).limit(1)
        return self.session.scalar(query)

    def save(self, rate: ExchangeRate) -> ExchangeRate:
        """Replaces a rate fetched on the same day."""
        return self.session.merge(rate)
