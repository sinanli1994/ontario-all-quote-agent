from datetime import date, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PrivateModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ClaimType(StrEnum):
    COLLISION = "collision"
    COMPREHENSIVE = "comprehensive"
    LIABILITY = "liability"
    OTHER = "other"


class ConvictionType(StrEnum):
    MINOR = "minor"
    MAJOR = "major"
    CRIMINAL = "criminal"


class OwnershipType(StrEnum):
    OWNED = "owned"
    FINANCED = "financed"
    LEASED = "leased"


class VehicleUse(StrEnum):
    PLEASURE = "pleasure"
    COMMUTE = "commute"
    BUSINESS = "business"


class Address(PrivateModel):
    street: str = Field(min_length=1, repr=False)
    unit: str | None = Field(default=None, repr=False)
    city: str = Field(min_length=1, repr=False)
    province: Literal["ON"] = Field(default="ON", repr=False)
    postal_code: str = Field(min_length=6, max_length=7, repr=False)


class ClaimRecord(PrivateModel):
    claim_date: date = Field(repr=False)
    at_fault_percent: int = Field(ge=0, le=100, repr=False)
    claim_type: ClaimType = Field(repr=False)


class ConvictionRecord(PrivateModel):
    conviction_date: date = Field(repr=False)
    conviction_type: ConvictionType = Field(repr=False)


class DriverProfile(PrivateModel):
    legal_name: str = Field(min_length=1, repr=False)
    date_of_birth: date = Field(repr=False)
    licence_number: str = Field(min_length=5, repr=False)
    licence_class: str = Field(min_length=1, repr=False)
    first_licensed_date: date = Field(repr=False)
    gender: str | None = Field(default=None, repr=False)
    marital_status: str | None = Field(default=None, repr=False)
    email: str | None = Field(default=None, repr=False)
    phone: str | None = Field(default=None, repr=False)
    current_insurer: str | None = Field(default=None, repr=False)
    continuous_insurance_years: int = Field(default=0, ge=0, repr=False)
    claims: list[ClaimRecord] = Field(default_factory=list, repr=False)
    convictions: list[ConvictionRecord] = Field(default_factory=list, repr=False)


class VehicleProfile(PrivateModel):
    vin: str = Field(min_length=17, max_length=17, repr=False)
    year: int = Field(ge=1900, le=2100, repr=False)
    make: str = Field(min_length=1, repr=False)
    model: str = Field(min_length=1, repr=False)
    ownership: OwnershipType = Field(repr=False)
    primary_use: VehicleUse = Field(repr=False)
    annual_km: int = Field(gt=0, repr=False)
    commute_km: int | None = Field(default=None, ge=0, repr=False)


class CoveragePreferences(PrivateModel):
    effective_date: date = Field(repr=False)
    liability_limit: int = Field(gt=0, repr=False)
    collision: bool = Field(repr=False)
    comprehensive: bool = Field(repr=False)
    collision_deductible: int | None = Field(default=None, ge=0, repr=False)
    comprehensive_deductible: int | None = Field(default=None, ge=0, repr=False)


class PrivateProfile(PrivateModel):
    driver: DriverProfile = Field(repr=False)
    address: Address = Field(repr=False)
    vehicle: VehicleProfile = Field(repr=False)
    coverage: CoveragePreferences = Field(repr=False)


class ConsentInput(PrivateModel):
    personal_use_confirmed: bool
    truthful_information_confirmed: bool
    sensitive_data_handling_acknowledged: bool
    no_purchase_or_bind_confirmed: bool

    @model_validator(mode="after")
    def all_required(self) -> "ConsentInput":
        if not all(
            (
                self.personal_use_confirmed,
                self.truthful_information_confirmed,
                self.sensitive_data_handling_acknowledged,
                self.no_purchase_or_bind_confirmed,
            )
        ):
            raise ValueError("all consent acknowledgements are required")
        return self


class ProfileStatus(BaseModel):
    configured: bool
    updated_at: datetime | None = None

