"""Database tables. Importing this package registers all of them in Base.metadata."""

from app.models.account import Account, AccountKind, AccountRate, Currency
from app.models.car import Car, CarCost, CarCostKind
from app.models.exchange_rate import ExchangeRate
from app.models.goal import Goal
from app.models.interest import InterestPosting
from app.models.plan import IncomeMethod, Plan
from app.models.portfolio import (
    PortfolioDeposit,
    PortfolioLot,
    PortfolioPosition,
    PortfolioSync,
    PortfolioValue,
)
from app.models.subscription import Subscription, SubscriptionPayment, SubscriptionType
from app.models.transaction import Transaction, TransactionType

__all__ = [
    "Account",
    "AccountKind",
    "AccountRate",
    "Car",
    "CarCost",
    "CarCostKind",
    "Currency",
    "ExchangeRate",
    "Goal",
    "IncomeMethod",
    "InterestPosting",
    "Plan",
    "PortfolioDeposit",
    "PortfolioLot",
    "PortfolioPosition",
    "PortfolioSync",
    "PortfolioValue",
    "Subscription",
    "SubscriptionPayment",
    "SubscriptionType",
    "Transaction",
    "TransactionType",
]
