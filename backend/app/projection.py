"""Monthly balance projection starting today, at today's exchange rate."""

from datetime import date as Date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import ForeignKey, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from .accounts import Account, AccountKind, balance
from .db import Base, get_or_404, get_session
from .goals import add_months
from .rates import Converter
from .savings import savings_step
from .subscriptions import Subscription

router = APIRouter(prefix="/api", tags=["projection"])
Db = Annotated[Session, Depends(get_session)]


class Plan(Base):
    """A single row with id 1. Amounts are in the currency of the main account."""

    __tablename__ = "plan"

    id: Mapped[int] = mapped_column(primary_key=True)
    main_account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    monthly_income: Mapped[int]
    monthly_expenses: Mapped[int]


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
    return session.get(Plan, 1)


@router.put("/plan")
def put_plan(body: PlanBody, session: Db) -> PlanBody:
    account = get_or_404(session, Account, body.main_account_id, "Účet neexistuje.")
    if account.kind == AccountKind.sporiaci:
        raise HTTPException(422, "Hlavný účet nemôže byť sporiaci.")
    plan = session.merge(Plan(id=1, **body.model_dump()))
    session.commit()
    return plan


def project(session: Session, plan: Plan, months: int, today: Date) -> list[ProjectionPoint]:
    converter = Converter(session)
    accounts = {a.id: a for a in session.scalars(select(Account).order_by(Account.id))}
    main = accounts[plan.main_account_id]
    balances = {id: balance(session, account, today) for id, account in accounts.items()}

    # Fixed monthly changes except interest and deposits, which savings_step handles.
    monthly = dict.fromkeys(accounts, 0)
    monthly[main.id] += plan.monthly_income - plan.monthly_expenses
    for subscription in session.scalars(select(Subscription).filter_by(active=True)):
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
    plan = session.get(Plan, 1)
    if plan is None:
        raise HTTPException(409, "Najprv nastav plán s hlavným účtom, príjmom a výdavkami.")
    return project(session, plan, months, Date.today())
