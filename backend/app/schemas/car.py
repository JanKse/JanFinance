from datetime import date as Date

from pydantic import BaseModel, ConfigDict, Field

from app.models import CarCostKind
from app.schemas.limits import Day, Money


class CarIn(BaseModel):
    name: str = Field(min_length=1)


class CarOut(CarIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class CarCostIn(BaseModel):
    date: Day
    amount: Money = Field(gt=0)
    account_id: int
    kind: CarCostKind
    litres: float | None = Field(None, gt=0, le=10**5)
    odometer: int | None = Field(None, ge=0, le=10**7)
    note: str = ""


class CarCostOut(CarCostIn):
    date: Date
    transaction_id: int
