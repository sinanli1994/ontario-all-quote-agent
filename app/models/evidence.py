from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict

from app.models.status import MarketStatus


class ArtifactType(StrEnum):
    REDACTED_SCREENSHOT = "redacted_screenshot"
    STRUCTURED_OUTCOME = "structured_outcome"
    SOURCE_ROUTE_SNAPSHOT = "source_route_snapshot"


class EvidenceRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    evidence_id: str
    attempt_id: str
    artifact_type: ArtifactType
    outcome_status: MarketStatus | None = None
    source_url: str | None = None
    public_phone_route: str | None = None
    captured_at: datetime
    evidence_hash: str
    artifact_path: str
    redaction_confirmed: bool
    structured_outcome: dict[str, object] | None = None

