from datetime import date as Date

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models import TransactionType
from app.schemas.limits import Day, Money


class TransactionIn(BaseModel):
    date: Day
    type: TransactionType
    amount: Money = Field(gt=0, description="Always positive, type gives the direction")
    account_id: int
    to_account_id: int | None = None
    to_amount: Money | None = Field(
        None, gt=0, description="Credited amount, only for transfers between currencies"
    )
    category: str = ""
    note: str = ""

    @model_validator(mode="after")
    def check_target(self):
        if self.type == TransactionType.prevod:
            if self.to_account_id is None or self.to_account_id == self.account_id:
                raise ValueError("Prevod potrebuje iný cieľový účet.")
        elif self.to_account_id is not None or self.to_amount is not None:
            raise ValueError("Cieľový účet má len prevod.")
        return self


class TransactionOut(TransactionIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    date: Date
