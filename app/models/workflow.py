from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from app.models.privacy import ConsentInput
from app.models.quote import QuoteResultInput
from app.models.status import MarketStatus


class AttemptLifecycle(StrEnum):
    PENDING = "pending"
    COMPLETE = "complete"


class SessionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    consent: ConsentInput


class OutcomeSubmission(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    status: MarketStatus
    reason_code: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9_]*$")
    source_url: str | None = None
    public_phone_route: str | None = None
    quotes: list[QuoteResultInput] = Field(default_factory=list)
    captured_at: datetime | None = None

