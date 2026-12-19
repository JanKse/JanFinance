from datetime import date as Date

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.dates import add_months
from app.errors import ConflictError, InvalidError, found
from app.models import Account, AccountKind, Goal
from app.repositories import AccountRepository, GoalRepository
from app.schemas.goal import GoalIn, GoalOut
from app.services.interest import savings_step

MAX_MONTHS = 600


def reached_on(saved: int, target: int, account: Account, today: Date) -> Date | None:
    for month in range(MAX_MONTHS + 1):
        if saved >= target:
            return add_months(today, month)
        saved = savings_step(saved, account)
    return None


def goal_out(session: Session, goal: Goal) -> GoalOut:
    today = Date.today()
    accounts = AccountRepository(session)
    account = found(accounts.get(goal.account_id), "Účet neexistuje.")
    saved = accounts.balance(account, today)
    reached = reached_on(saved, goal.target, account, today)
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
        percent=round(min(max(saved, 0) / goal.target, 1) * 100, 1),
        reached_on=reached,
        on_track=on_track,
    )


def all_goals(session: Session) -> list[GoalOut]:
    return [goal_out(session, goal) for goal in GoalRepository(session).all()]


def save_goal(session: Session, goal: Goal, body: GoalIn) -> GoalOut:
    account = found(AccountRepository(session).get(body.account_id), "Účet neexistuje.")
    if account.kind != AccountKind.sporiaci:
        raise InvalidError("Cieľ potrebuje sporiaci účet.")
    for name, value in body.model_dump().items():
        setattr(goal, name, value)
    try:
        GoalRepository(session).add(goal)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise ConflictError("Tento účet už patrí inému cieľu.") from error
    return goal_out(session, goal)
