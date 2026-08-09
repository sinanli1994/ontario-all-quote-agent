from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator

from app.models.status import MarketStatus


class DistributionType(StrEnum):
    DIRECT_WRITER = "direct_writer"
    AGENT = "agent"
    BROKER = "broker"
    AGGREGATOR = "aggregator"
    AFFINITY = "affinity"
    SPECIALTY = "specialty"


class MarketRegistryRecord(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    registry_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    legal_underwriter: str | None = None
    insurer_group: str | None = None
    brand_or_program: str
    distribution_type: DistributionType
    product_scope: list[str] = Field(min_length=1)
    distinct_rate_source_id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]*$")
    quote_url: HttpUrl | None = None
    public_phone_route: str | None = None
    licensed_intermediary: str | None = None
    requirements: list[str] = Field(default_factory=list)
    automation_notes: str | None = None
    status: MarketStatus
    source_url: HttpUrl
    last_verified_at: datetime
    evidence_artifact: str | None = None

    @model_validator(mode="after")
    def validate_distribution(self) -> "MarketRegistryRecord":
        if self.distribution_type == DistributionType.DIRECT_WRITER and not self.legal_underwriter:
            notes = (self.automation_notes or "").lower()
            underwriter_intentionally_deferred = (
                self.status
                in {MarketStatus.MANUAL_HANDOFF, MarketStatus.UNRESOLVED}
                and "legal underwriter" in notes
                and ("capture" in notes or "resolve" in notes)
            )
            if not underwriter_intentionally_deferred:
                raise ValueError(
                    "direct writers require legal_underwriter unless later resolution is explicit"
                )
        if not self.quote_url and not self.public_phone_route and self.status == MarketStatus.MANUAL_HANDOFF:
            raise ValueError("manual_handoff registry records require a public route")
        return self


class RouteInstruction(BaseModel):
    registry_id: str
    brand_or_program: str
    quote_url: str | None
    public_phone_route: str | None
    checkpoint: str
