from datetime import date as Date
from fractions import Fraction

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.dates import add_months
from app.errors import ConflictError, InvalidError, found
from app.models import Account, AccountKind, Goal
from app.repositories import AccountRepository, GoalRepository
from app.schemas.goal import GoalIn, GoalOut
from app.services.income import DepositShares, deposit_shares
from app.services.interest import savings_step
from app.services.outlook import Outlook

MAX_MONTHS = 600


def reached_on(
    saved: int, target: int, account: Account, share: Fraction, outlook: Outlook
) -> Date | None:
    """The share says how much of the planned deposit can be afforded."""
    deposit = int(account.monthly_deposit * share)
    for month in range(MAX_MONTHS + 1):
        if saved >= target:
            return add_months(outlook.today, month)
        saved = savings_step(saved, account, deposit) + outlook.change(account, month + 1)
    return None


async def goal_out(
    session: AsyncSession, goal: Goal, shares: DepositShares, outlook: Outlook
) -> GoalOut:
    today = outlook.today
    accounts = AccountRepository(session)
    account = found(await accounts.get(goal.account_id), "Účet neexistuje.")
    saved = await accounts.balance(account, today)
    reached = reached_on(saved, goal.target, account, shares.expected, outlook)
    pessimistic = None
    if shares.pessimistic is not None:
        pessimistic = reached_on(saved, goal.target, account, shares.pessimistic, outlook)
    on_track = None
    if goal.deadline is not None:
        on_track = saved >= goal.target or (reached is not None and reached <= goal.deadline)
    return GoalOut(
        id=goal.id,
        name=goal.name,
        target=goal.target,
        deadline=goal.deadline,
        account_id=goal.account_id,
        currency=account.currency,
        saved=saved,
        remaining=max(goal.target - saved, 0),
        # Rounded down, 100 means that nothing is missing.
        percent=min(max(saved, 0) * 1000 // goal.target, 1000) / 10,
        reached_on=reached,
        pessimistic_reached_on=pessimistic,
        on_track=on_track,
    )


async def all_goals(session: AsyncSession) -> list[GoalOut]:
    goals = await GoalRepository(session).all()
    if not goals:
        return []
    today = Date.today()
    shares, outlook = await deposit_shares(session, today), await Outlook.load(session, today)
    return [await goal_out(session, goal, shares, outlook) for goal in goals]


async def save_goal(session: AsyncSession, goal: Goal, body: GoalIn) -> GoalOut:
    account = found(await AccountRepository(session).get(body.account_id), "Účet neexistuje.")
    if account.kind != AccountKind.sporiaci:
        raise InvalidError("Cieľ potrebuje sporiaci účet.")
    for name, value in body.model_dump().items():
        setattr(goal, name, value)
    try:
        await GoalRepository(session).add(goal)
    except IntegrityError as error:
        await session.rollback()
        raise ConflictError("Tento účet už patrí inému cieľu.") from error
    # Before the commit. An unavailable exchange rate must not report a saved goal as failed.
    today = Date.today()
    shares, outlook = await deposit_shares(session, today), await Outlook.load(session, today)
    result = await goal_out(session, goal, shares, outlook)
    await session.commit()
    return result
