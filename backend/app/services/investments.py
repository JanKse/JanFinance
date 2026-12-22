"""Investments from IBKR: downloaded once a day and shown from the database."""

import asyncio
import logging
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from datetime import date as Date
from decimal import ROUND_HALF_UP, Decimal
from itertools import pairwise

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession

from app.config import flex_access
from app.dates import add_months
from app.errors import AppError, ConflictError, UnavailableError
from app.models import (
    PortfolioDeposit,
    PortfolioLot,
    PortfolioPosition,
    PortfolioSync,
    PortfolioValue,
)
from app.repositories import PortfolioRepository
from app.schemas.flex import FlexPosition, FlexStatement
from app.schemas.investments import (
    CurrencyRate,
    DepositOut,
    Investments,
    LotOut,
    Performance,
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
# The exchange is closed for at most a few days in a row.
LONGEST_BREAK = timedelta(days=7)

logger = logging.getLogger(__name__)
running = asyncio.Lock()


def now() -> datetime:
    """Naive UTC, SQLite does not keep time zones."""
    return datetime.now(UTC).replace(tzinfo=None)


def hundredths(value: Decimal) -> int:
    return int((value * 100).quantize(Decimal(1), ROUND_HALF_UP))


def optional_hundredths(value: Decimal | None) -> int | None:
    return None if value is None else hundredths(value)


def key(row: FlexPosition) -> tuple[str, str]:
    """Identifies the security."""
    return row.conid or row.symbol, row.currency


def stored_lot(row: FlexPosition) -> PortfolioLot:
    return PortfolioLot(
        opened_on=row.openDateTime,
        quantity=float(row.position),
        open_price=None if row.openPrice is None else float(row.openPrice),
        value=hundredths(row.positionValue),
        cost=optional_hundredths(row.costBasisMoney),
        unrealized_pnl=optional_hundredths(row.fifoPnlUnrealized),
    )


def stored_position(rows: list[FlexPosition], lots: list[FlexPosition]) -> PortfolioPosition:
    """The rows are a single summary, or all lots if the statement has no summaries."""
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
        lots=[stored_lot(row) for row in lots],
    )


async def save_statement(
    session: AsyncSession, statement: FlexStatement, state: PortfolioSync
) -> None:
    repository = PortfolioRepository(session)
    previous = await repository.latest()
    positions: dict[tuple[str, str], list[FlexPosition]] = defaultdict(list)
    for row in statement.positions:
        positions[key(row)].append(row)
    lots: dict[tuple[str, str], list[FlexPosition]] = defaultdict(list)
    for row in statement.lots:
        lots[key(row)].append(row)
    await repository.save(
        [
            PortfolioValue(
                date=value.reportDate,
                currency=value.currency,
                total=hundredths(value.total),
                cash=hundredths(value.cash),
            )
            for value in statement.values
        ],
        [stored_position(rows, lots[id]) for id, rows in positions.items()],
    )
    if statement.deposits is None:
        # Later deposits would be missing, so the older ones are useless for the return.
        state.deposits_since = None
        return
    first_day = min(value.reportDate for value in statement.values)
    # The first value can be from the day before the period, whose deposits are not in the
    # statement. Deleting from there would lose a stored one. Starting no later than the oldest
    # downloaded deposit makes sure that none is stored twice.
    replaced_from = min(
        [statement.from_date or first_day, *(row.reportDate for row in statement.deposits)]
    )
    await repository.replace_deposits(
        replaced_from,
        [
            PortfolioDeposit(
                date=row.reportDate,
                currency=row.currency,
                amount=hundredths(row.amount),
                amount_base=hundredths(row.amount * row.fxRateToBase),
            )
            for row in statement.deposits
        ],
    )
    covered_from = statement.from_date or first_day
    if previous is not None and covered_from - previous.date > LONGEST_BREAK:
        # Nothing is known about the deposits in between.
        state.deposits_since = first_day
    else:
        state.deposits_since = min(state.deposits_since or first_day, first_day)


async def sync(session: AsyncSession) -> None:
    """Downloads the portfolio. A failure is stored and keeps the previous data."""
    access = flex_access()
    if access is None:
        raise ConflictError("Prístup do IBKR nie je nastavený.")
    if running.locked():
        raise ConflictError("Investície sa práve sťahujú.")
    async with running:
        state = await PortfolioRepository(session).start_sync(now())
        logger.info("Downloading investments from IBKR")
        # Nothing may stay locked in the database while waiting for IBKR.
        await session.commit()
        try:
            statement = await flex.download(*access)
            await save_statement(session, statement, state)
            state.succeeded_at, state.error = now(), None
            await session.commit()
        except asyncio.CancelledError:
            # The app is being stopped, the next start should not wait for hours.
            await store_failure(session, None)
            raise
        except AppError as error:
            logger.warning("Investments not downloaded: %s", error.detail)
            await store_failure(session, error.detail)
            raise
        except Exception as error:
            # Only the type, the message could contain amounts.
            logger.error("Investments not saved: %s", type(error).__name__)
            detail = "Investície sa nepodarilo uložiť, skús to znova."
            await store_failure(session, detail)
            raise UnavailableError(detail) from error
        logger.info(
            "Investments downloaded: %d position rows, %d lots, %s deposits, %d days up to %s",
            len(statement.positions),
            len(statement.lots),
            "no" if statement.deposits is None else len(statement.deposits),
            len(statement.values),
            max(value.reportDate for value in statement.values),
        )


async def store_failure(session: AsyncSession, detail: str | None) -> None:
    """Keeps the previous data. Without a detail the download is due again right away."""
    await session.rollback()
    values = {"error": detail} if detail else {"attempted_at": None}
    await session.execute(update(PortfolioSync).values(**values))
    await session.commit()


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
    configured = None
    while True:
        try:
            access = flex_access()
            if configured != (access is not None):
                configured = access is not None
                logger.info("IBKR access is %s", "configured" if configured else "not configured")
            if configured:
                async with AsyncSession(engine, expire_on_commit=False) as session:
                    if is_due(await PortfolioRepository(session).sync_state(), now()):
                        await sync(session)
        except AppError as error:
            # Failures of a download are stored and shown to the user.
            logger.info("Investments are not up to date: %s", error.detail)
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


def time_weighted(history: list[PortfolioValue], deposits: list[PortfolioDeposit]) -> float | None:
    """Chained daily returns. A deposit counts at the end of its day."""
    factor = 1.0
    for before, after in pairwise(history):
        if before.total < 0:
            return None
        if before.total == 0:
            continue  # nothing was invested that day
        moved = sum(row.amount_base for row in deposits if before.date < row.date <= after.date)
        factor *= (after.total - moved) / before.total
    return round((factor - 1) * 100, 2) if any(value.total for value in history[:-1]) else None


def performance(
    history: list[PortfolioValue], deposits: list[PortfolioDeposit]
) -> Performance | None:
    """Deposits have to be after the first day, its value already includes the older ones."""
    if len(history) < 2:
        return None
    first, last = history[0], history[-1]
    deposits = [row for row in deposits if row.date <= last.date]
    # An account that starts empty has nothing to earn on before the first deposit.
    start = deposits[0].date if first.total == 0 and deposits else first.date
    days = max((last.date - start).days, 1)
    gain = last.total - first.total - sum(row.amount_base for row in deposits)
    invested = first.total + sum(
        row.amount_base * (last.date - row.date).days / days for row in deposits
    )
    return Performance(
        since=first.date,
        start_total=first.total,
        deposited=sum(row.amount_base for row in deposits if row.amount_base > 0),
        withdrawn=-sum(row.amount_base for row in deposits if row.amount_base < 0),
        gain=gain,
        return_percent=round(gain / invested * 100, 2) if invested > 0 else None,
        time_weighted_percent=time_weighted(history, deposits),
        deposits=[DepositOut.model_validate(row) for row in deposits],
    )


def tax_free_on(lot: PortfolioLot, category: str) -> Date | None:
    """Slovak income tax act 595/2003, section 9 (1) k): securities traded on a regulated market
    are exempt after one year from their acquisition. Derivatives are not securities.

    The act also needs the security to be listed for over a year, which IBKR does not report.
    """
    if category != "STK" or lot.quantity <= 0 or lot.opened_on is None:
        return None
    return add_months(lot.opened_on, 12) + timedelta(days=1)


def position_out(
    row: PortfolioPosition, base: str, converter: Converter, today: Date
) -> PositionOut:
    def eur(amount: int) -> int:
        in_base = Decimal(amount) * Decimal(str(row.fx_rate_to_base))
        return converter.to_eur(int(in_base.quantize(Decimal(1), ROUND_HALF_UP)), base)

    lots = []
    for lot in row.lots:
        free_on = tax_free_on(lot, row.category)
        lots.append(
            LotOut(
                acquired_on=lot.opened_on,
                quantity=lot.quantity,
                open_price=lot.open_price,
                value=lot.value,
                value_eur=eur(lot.value),
                cost=lot.cost,
                unrealized_pnl=lot.unrealized_pnl,
                unrealized_pnl_eur=None if lot.unrealized_pnl is None else eur(lot.unrealized_pnl),
                tax_free_on=free_on,
                days_left=None if free_on is None else max((free_on - today).days, 0),
            )
        )
    known = bool(lots) and all(lot.tax_free_on is not None for lot in lots)
    return PositionOut(
        symbol=row.symbol,
        description=row.description,
        category=row.category,
        isin=row.isin,
        currency=row.currency,
        quantity=row.quantity,
        price=row.price,
        value=row.value,
        value_eur=eur(row.value),
        cost=row.cost,
        unrealized_pnl=row.unrealized_pnl,
        unrealized_pnl_eur=None if row.unrealized_pnl is None else eur(row.unrealized_pnl),
        tax_free_quantity=sum(lot.quantity for lot in lots if lot.days_left == 0)
        if known
        else None,
        lots=lots,
    )


async def build_portfolio(session: AsyncSession, today: Date) -> Portfolio | None:
    repository = PortfolioRepository(session)
    latest = await repository.latest()
    if latest is None:
        return None
    base = latest.currency
    converter = await Converter.load(session, [base])
    history = [value for value in await repository.history() if value.currency == base]
    state = await repository.sync_state()
    known = []
    if state is not None and state.deposits_since is not None:
        known = [value for value in history if value.date >= state.deposits_since]

    return Portfolio(
        date=latest.date,
        currency=base,
        total=latest.total,
        cash=latest.cash,
        total_eur=converter.to_eur(latest.total, base),
        cash_eur=converter.to_eur(latest.cash, base),
        rate=CurrencyRate.model_validate(converter.rates[base]) if converter.rates else None,
        positions=[
            position_out(row, base, converter, today) for row in await repository.positions()
        ],
        performance=performance(known, await repository.deposits(known[0].date)) if known else None,
        history=[PortfolioPoint.model_validate(value) for value in history],
    )


async def build_investments(session: AsyncSession) -> Investments:
    error = None
    try:
        configured = flex_access() is not None
    except AppError as failure:
        configured, error = False, failure.detail
    state = await PortfolioRepository(session).sync_state()
    return Investments(
        configured=configured,
        updated_at=state.succeeded_at.replace(tzinfo=UTC)
        if state is not None and state.succeeded_at is not None
        else None,
        error=error or (state.error if state is not None else None),
        portfolio=await build_portfolio(session, datetime.now().date()),
    )
