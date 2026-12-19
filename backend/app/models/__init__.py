"""Database tables. Importing this package registers all of them in Base.metadata."""

from app.models.account import Account, AccountKind, Currency
from app.models.car import Car, CarCost, CarCostKind
from app.models.exchange_rate import ExchangeRate
from app.models.goal import Goal
from app.models.interest import InterestPosting
from app.models.plan import Plan
from app.models.subscription import Subscription, SubscriptionPayment
from app.models.transaction import Transaction, TransactionType

__all__ = [
    "Account",
    "AccountKind",
    "Car",
    "CarCost",
    "CarCostKind",
    "Currency",
    "ExchangeRate",
    "Goal",
    "InterestPosting",
    "Plan",
    "Subscription",
    "SubscriptionPayment",
    "Transaction",
    "TransactionType",
]
