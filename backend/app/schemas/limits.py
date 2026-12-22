"""Bounds of values entered by the user. They catch typos such as the year 26."""

from datetime import date as Date
from typing import Annotated

from pydantic import Field

FIRST_DAY = Date(1990, 1, 1)
LAST_DAY = Date(2100, 12, 31)
MAX_AMOUNT = 10**12

Day = Annotated[Date, Field(ge=FIRST_DAY, le=LAST_DAY)]
Money = Annotated[int, Field(ge=-MAX_AMOUNT, le=MAX_AMOUNT)]
