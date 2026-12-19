from datetime import date as Date

from pydantic import BaseModel, Field, model_validator

from app.models import AccountKind, Currency

# Withholding tax on interest in %, default by currency. Can be changed per account.
DEFAULT_TAX = {Currency.EUR: 19.0, Currency.CZK: 15.0}


class AccountIn(BaseModel):
    name: str = Field(min_length=1)
    kind: AccountKind
    currency: Currency = Currency.EUR
    opening: int = Field(0, description="Balance in minor units as of opened_on")
    opened_on: Date
    rate: float = Field(0, ge=0, le=100, description="Annual interest in %, savings account only")
    tax_rate: float | None = Field(
        None, ge=0, le=100, description="Tax on interest in %, default by currency"
    )
    monthly_deposit: int = Field(0, ge=0, description="Planned deposit, savings account only")

    @model_validator(mode="after")
    def check_savings(self):
        if self.tax_rate is None:
            self.tax_rate = DEFAULT_TAX[self.currency]
        if self.kind != AccountKind.sporiaci and (self.rate or self.monthly_deposit):
            raise ValueError("Úrok a mesačný vklad má len sporiaci účet.")
        return self


class AccountOut(AccountIn):
    id: int
    balance: int
