"""Monthly balance projection starting today, at today's exchange rate."""

from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from .db import found, get_session
from .goals import add_months
from .models import AccountKind, Plan
from .rates import Converter
from .repositories import AccountRepository, PlanRepository, SubscriptionRepository
from .savings import savings_step

router = APIRouter(prefix="/api", tags=["projection"])
Db = Annotated[Session, Depends(get_session)]


class PlanBody(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    main_account_id: int
    monthly_income: int = Field(ge=0)
    monthly_expenses: int = Field(
        ge=0, description="Regular expenses without subscriptions and savings deposits"
    )


class ProjectionPoint(BaseModel):
    date: Date
    total_eur: int
    balances: dict[int, int] = Field(description="Balances by account id, in the account currency")


@router.get("/plan")
def get_plan(session: Db) -> PlanBody | None:
    plan = PlanRepository(session).current()
    return PlanBody.model_validate(plan) if plan else None


@router.put("/plan")
def put_plan(body: PlanBody, session: Db) -> PlanBody:
    account = found(AccountRepository(session).get(body.main_account_id), "Účet neexistuje.")
    if account.kind == AccountKind.sporiaci:
        raise HTTPException(422, "Hlavný účet nemôže byť sporiaci.")
    plan = PlanRepository(session).save(**body.model_dump())
    session.commit()
    return PlanBody.model_validate(plan)


def project(session: Session, plan: Plan, months: int, today: Date) -> list[ProjectionPoint]:
    converter = Converter(session)
    repository = AccountRepository(session)
    accounts = {account.id: account for account in repository.all()}
    main = accounts[plan.main_account_id]
    balances = {id: repository.balance(account, today) for id, account in accounts.items()}

    # Fixed monthly changes except interest and deposits, which savings_step handles.
    monthly = dict.fromkeys(accounts, 0)
    monthly[main.id] += plan.monthly_income - plan.monthly_expenses
    for subscription in SubscriptionRepository(session).all(active_only=True):
        monthly[subscription.account_id] -= subscription.amount
    for account in accounts.values():
        monthly[main.id] -= converter.convert(
            account.monthly_deposit, account.currency, main.currency
        )

    points = []
    for month in range(months + 1):
        if month:
            balances = {
                id: savings_step(value, accounts[id]) + monthly[id]
                for id, value in balances.items()
            }
        total = sum(converter.to_eur(v, accounts[id].currency) for id, v in balances.items())
        points.append(
            ProjectionPoint(date=add_months(today, month), total_eur=total, balances=balances)
        )
    return points


@router.get("/projection")
def get_projection(
    session: Db, months: Annotated[int, Query(ge=1, le=360)] = 12
) -> list[ProjectionPoint]:
    plan = PlanRepository(session).current()
    if plan is None:
        raise HTTPException(409, "Najprv nastav plán s hlavným účtom, príjmom a výdavkami.")
    return project(session, plan, months, Date.today())
