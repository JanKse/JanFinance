"""Investments from IBKR: downloaded once a day and shown from the database."""

import asyncio
import logging
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.config import FlexSettings
from app.errors import AppError, ConflictError
from app.models import PortfolioPosition, PortfolioSync, PortfolioValue
from app.repositories import PortfolioRepository
from app.schemas.flex import FlexPosition, FlexStatement
from app.schemas.investments import (
    CurrencyRate,
    Investments,
    Portfolio,
    PortfolioPoint,
    PositionOut,
)
from app.services import flex
from app.services.exchange_rates import Converter

CHECK_EVERY = timedelta(minutes=15)
RETRY_AFTER = timedelta(hours=4)
# Assumes that the statement for a US trading day is ready by 6:00 UTC.
DAY_STARTS = timedelta(hours=6)

logger = logging.getLogger(__name__)
running = asyncio.Lock()


def now() -> datetime:
    """Naive UTC, SQLite does not keep time zones."""
    return datetime.now(UTC).replace(tzinfo=None)


def hundredths(value: Decimal) -> int:
    return int((value * 100).quantize(Decimal(1), ROUND_HALF_UP))


def merge_lots(rows: list[FlexPosition]) -> PortfolioPosition:
    """One position from all its lots."""
    first = rows[0]
    costs = [row.costBasisMoney for row in rows if row.costBasisMoney is not None]
    pnls = [row.fifoPnlUnrealized for row in rows if row.fifoPnlUnrealized is not None]
    return PortfolioPosition(
        symbol=first.symbol,
        description=first.description,
        category=first.assetCategory,
        isin=first.isin,
        currency=first.currency,
        quantity=float(sum(row.position for row in rows)),
        price=float(first.markPrice),
        value=hundredths(sum((row.positionValue for row in rows), Decimal(0))),
        # An incomplete sum would be misleading.
        cost=hundredths(sum(costs, Decimal(0))) if len(costs) == len(rows) else None,
        unrealized_pnl=hundredths(sum(pnls, Decimal(0))) if len(pnls) == len(rows) else None,
        fx_rate_to_base=float(first.fxRateToBase),
    )


async def save_statement(session: AsyncSession, statement: FlexStatement) -> None:
    lots: dict[tuple[str, str], list[FlexPosition]] = defaultdict(list)
    for row in statement.positions:
        lots[row.conid or row.symbol, row.currency].append(row)
    await PortfolioRepository(session).save(
        [
            PortfolioValue(
                date=value.reportDate,
                currency=value.currency,
                total=hundredths(value.total),
                cash=hundredths(value.cash),
            )
            for value in statement.values
        ],
        [merge_lots(rows) for rows in lots.values()],
    )


async def sync(session: AsyncSession) -> None:
    """Downloads the portfolio. A failure is stored and keeps the previous data."""
    settings = FlexSettings()
    if settings.token is None or settings.query_id is None:
        raise ConflictError("Prístup do IBKR nie je nastavený.")
    if running.locked():
        raise ConflictError("Investície sa práve sťahujú.")
    async with running:
        state = await PortfolioRepository(session).start_sync(now())
        logger.info("Downloading investments from IBKR")
        # Nothing may stay locked in the database while waiting for IBKR.
        await session.commit()
        try:
            statement = await flex.download(settings.token.get_secret_value(), settings.query_id)
        except AppError as error:
            logger.warning("Investments not downloaded: %s", error.detail)
            state.error = error.detail
            await session.commit()
            raise
        await save_statement(session, statement)
        state.succeeded_at, state.error = now(), None
        await session.commit()
        logger.info(
            "Investments downloaded: %d position rows, %d days up to %s",
            len(statement.positions),
            len(statement.values),
            max(value.reportDate for value in statement.values),
        )


def is_due(state: PortfolioSync | None, at: datetime) -> bool:
    """Once a day, a failed download is repeated after a few hours."""
    if state is None:
        return True
    if (
        state.succeeded_at is not None
        and (state.succeeded_at - DAY_STARTS).date() >= (at - DAY_STARTS).date()
    ):
        return False
    return state.attempted_at is None or at - state.attempted_at >= RETRY_AFTER


async def sync_daily(engine: AsyncEngine) -> None:
    """Runs in the background as long as the app does."""
    configured = FlexSettings().token is not None and FlexSettings().query_id is not None
    logger.info("IBKR access is %s", "configured" if configured else "not configured")
    while True:
        try:
            settings = FlexSettings()
            if settings.token is not None and settings.query_id is not None:
                async with AsyncSession(engine, expire_on_commit=False) as session:
                    if is_due(await PortfolioRepository(session).sync_state(), now()):
                        await sync(session)
        except AppError:
            pass  # stored by sync and shown to the user
        except Exception as error:
            # Only the type, the message could contain the request URL with the token.
            logger.error("Investments download failed: %s", type(error).__name__)
        await asyncio.sleep(CHECK_EVERY.total_seconds())


async def portfolio_eur(session: AsyncSession) -> int | None:
    latest = await PortfolioRepository(session).latest()
    if latest is None:
        return None
    converter = await Converter.load(session, [latest.currency])
    return converter.to_eur(latest.total, latest.currency)


async def build_portfolio(session: AsyncSession) -> Portfolio | None:
    repository = PortfolioRepository(session)
    latest = await repository.latest()
    if latest is None:
        return None
    base = latest.currency
    converter = await Converter.load(session, [base])

    def position_eur(amount: int, row: PortfolioPosition) -> int:
        in_base = Decimal(amount) * Decimal(str(row.fx_rate_to_base))
        return converter.to_eur(int(in_base.quantize(Decimal(1), ROUND_HALF_UP)), base)

    return Portfolio(
        date=latest.date,
        currency=base,
        total=latest.total,
        cash=latest.cash,
        total_eur=converter.to_eur(latest.total, base),
        cash_eur=converter.to_eur(latest.cash, base),
        rate=CurrencyRate.model_validate(converter.rates[base]) if converter.rates else None,
        positions=[
            PositionOut(
                symbol=row.symbol,
                description=row.description,
                category=row.category,
                isin=row.isin,
                currency=row.currency,
                quantity=row.quantity,
                price=row.price,
                value=row.value,
                value_eur=position_eur(row.value, row),
                cost=row.cost,
                unrealized_pnl=row.unrealized_pnl,
                unrealized_pnl_eur=None
                if row.unrealized_pnl is None
                else position_eur(row.unrealized_pnl, row),
            )
            for row in await repository.positions()
        ],
        history=[
            PortfolioPoint.model_validate(value)
            for value in await repository.history()
            if value.currency == base
        ],
    )


async def build_investments(session: AsyncSession) -> Investments:
    settings = FlexSettings()
    state = await PortfolioRepository(session).sync_state()
    return Investments(
        configured=settings.token is not None and settings.query_id is not None,
        updated_at=state.succeeded_at.replace(tzinfo=UTC)
        if state is not None and state.succeeded_at is not None
        else None,
        error=state.error if state is not None else None,
        portfolio=await build_portfolio(session),
    )
