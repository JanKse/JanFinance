from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import found, get_session
from .models import Account, AccountKind, Currency, Goal
from .repositories import AccountRepository, GoalRepository
from .savings import savings_step
from .subscriptions import on_day

router = APIRouter(prefix="/api/goals", tags=["goals"])
Db = Annotated[Session, Depends(get_session)]

MAX_MONTHS = 600


class GoalIn(BaseModel):
    name: str = Field(min_length=1)
    target: int = Field(gt=0)
    deadline: Date | None = None
    account_id: int


class GoalOut(GoalIn):
    id: int
    currency: Currency
    saved: int
    remaining: int
    percent: float
    reached_on: Date | None = Field(description="Estimated completion, null if not within 50 years")
    on_track: bool | None = Field(description="Whether the deadline will be met, null without one")


def add_months(day: Date, count: int) -> Date:
    month = day.month - 1 + count
    return on_day(day.year + month // 12, month % 12 + 1, day.day)


def reached_on(saved: int, target: int, account: Account, today: Date) -> Date | None:
    for month in range(MAX_MONTHS + 1):
        if saved >= target:
            return add_months(today, month)
        saved = savings_step(saved, account)
    return None


def to_out(session: Session, goal: Goal) -> GoalOut:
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
    return [to_out(session, goal) for goal in GoalRepository(session).all()]


def save(session: Session, goal: Goal, body: GoalIn) -> GoalOut:
    account = found(AccountRepository(session).get(body.account_id), "Účet neexistuje.")
    if account.kind != AccountKind.sporiaci:
        raise HTTPException(422, "Cieľ potrebuje sporiaci účet.")
    for name, value in body.model_dump().items():
        setattr(goal, name, value)
    try:
        GoalRepository(session).add(goal)
        session.commit()
    except IntegrityError as error:
        session.rollback()
        raise HTTPException(409, "Tento účet už patrí inému cieľu.") from error
    return to_out(session, goal)


@router.get("")
def list_goals(session: Db) -> list[GoalOut]:
    return all_goals(session)


@router.post("", status_code=201)
def create_goal(body: GoalIn, session: Db) -> GoalOut:
    return save(session, Goal(), body)


@router.put("/{id}")
def update_goal(id: int, body: GoalIn, session: Db) -> GoalOut:
    return save(session, found(GoalRepository(session).get(id), "Cieľ neexistuje."), body)


@router.delete("/{id}", status_code=204)
def delete_goal(id: int, session: Db) -> None:
    goals = GoalRepository(session)
    goals.delete(found(goals.get(id), "Cieľ neexistuje."))
    session.commit()
