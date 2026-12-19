from datetime import date as Date

from pydantic import BaseModel, ConfigDict, Field

from app.models import CarCostKind


class CarIn(BaseModel):
    name: str = Field(min_length=1)


class CarOut(CarIn):
    model_config = ConfigDict(from_attributes=True)
    id: int


class CarCostIn(BaseModel):
    date: Date
    amount: int = Field(gt=0)
    account_id: int
    kind: CarCostKind
    litres: float | None = Field(None, gt=0)
    odometer: int | None = Field(None, ge=0)
    note: str = ""


class CarCostOut(CarCostIn):
    transaction_id: int
