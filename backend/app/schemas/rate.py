from datetime import date as Date

from pydantic import BaseModel, ConfigDict, Field


class RateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    date: Date
    czk_per_eur: float


class PublishedRate(BaseModel):
    """One item of the API response."""

    date: Date
    rate: float = Field(gt=0, allow_inf_nan=False)
