from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class BillingPeriod(StrEnum):
    MONTHLY = "monthly"
    ANNUAL = "annual"


class CoverageItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    code: str = Field(pattern=r"^[a-z0-9][a-z0-9_]*$")
    included: bool | None = None
    limit_amount: Decimal | None = Field(default=None, ge=0)
    deductible_amount: Decimal | None = Field(default=None, ge=0)


class QuoteResultInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    provider_name: str = Field(min_length=1)
    original_premium: Decimal = Field(gt=0)
    billing_period: BillingPeriod
    currency: Literal["CAD"] = "CAD"
    coverages: list[CoverageItemInput] = Field(default_factory=list)
    quote_reference_id: str | None = None
    effective_date: date | None = None
    expiry_or_guarantee_date: date | None = None
    verification_may_change_premium: bool
    captured_at: datetime | None = None


class NormalizedQuote(BaseModel):
    quote_id: str
    provider_name: str
    original_premium: Decimal
    billing_period: BillingPeriod
    currency: Literal["CAD"]
    annual_premium: Decimal
    coverages: list[CoverageItemInput]
    quote_reference_id: str | None
    effective_date: date | None
    expiry_or_guarantee_date: date | None
    verification_may_change_premium: bool
    captured_at: datetime

