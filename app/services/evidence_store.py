import hashlib
import json
import os
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from PIL import Image, UnidentifiedImageError

from app.models.evidence import ArtifactType, EvidenceRecord
from app.models.status import MarketStatus


class EvidenceStore:
    def __init__(self, root: Path, max_bytes: int, max_image_pixels: int):
        self.root = root
        self.max_bytes = max_bytes
        self.max_image_pixels = max_image_pixels
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def sanitize_public_url(url: str | None, allowed_urls: list[str]) -> str | None:
        if url is None:
            return None
        candidate = urlsplit(url)
        if candidate.scheme != "https" or not candidate.hostname or candidate.username:
            raise ValueError("evidence source URL must be a public HTTPS URL")
        allowed_origins = {
            (parts.scheme, parts.hostname, parts.port)
            for parts in (urlsplit(item) for item in allowed_urls)
        }
        if (candidate.scheme, candidate.hostname, candidate.port) not in allowed_origins:
            raise ValueError("evidence source URL does not match the market registry")
        return urlunsplit((candidate.scheme, candidate.netloc, candidate.path, "", ""))

    def write_structured(
        self,
        *,
        attempt_id: str,
        status: MarketStatus,
        source_url: str | None,
        public_phone_route: str | None,
        captured_at: datetime,
        structured_outcome: dict[str, object],
    ) -> EvidenceRecord:
        evidence_id = str(uuid4())
        relative_path = f"{evidence_id}.json"
        payload = {
            "artifact_type": ArtifactType.STRUCTURED_OUTCOME.value,
            "attempt_id": attempt_id,
            "captured_at": captured_at.astimezone(timezone.utc).isoformat(),
            "outcome_status": status.value,
            "public_phone_route": public_phone_route,
            "source_url": source_url,
            "structured_outcome": structured_outcome,
        }
        contents = json.dumps(
            payload, sort_keys=True, separators=(",", ":"), default=str
        ).encode("utf-8")
        digest = hashlib.sha256(contents).hexdigest()
        self._atomic_write(relative_path, contents)
        return EvidenceRecord(
            evidence_id=evidence_id,
            attempt_id=attempt_id,
            artifact_type=ArtifactType.STRUCTURED_OUTCOME,
            outcome_status=status,
            source_url=source_url,
            public_phone_route=public_phone_route,
            captured_at=captured_at,
            evidence_hash=digest,
            artifact_path=relative_path,
            redaction_confirmed=True,
            structured_outcome=structured_outcome,
        )

    def write_redacted_screenshot(
        self,
        *,
        attempt_id: str,
        contents: bytes,
        content_type: str | None,
        redaction_confirmed: bool,
        source_url: str | None,
        public_phone_route: str | None,
        outcome_status: MarketStatus | None,
    ) -> EvidenceRecord:
        if not redaction_confirmed:
            raise ValueError("redaction confirmation is required")
        if content_type not in {"image/png", "image/jpeg"}:
            raise ValueError("only PNG and JPEG redacted screenshots are supported")
        if not contents or len(contents) > self.max_bytes:
            raise ValueError("redacted screenshot exceeds the configured size limit")
        try:
            with Image.open(BytesIO(contents)) as source:
                source.verify()
            with Image.open(BytesIO(contents)) as source:
                width, height = source.size
                if width * height > self.max_image_pixels:
                    raise ValueError("redacted screenshot exceeds the pixel limit")
                normalized = source.convert("RGBA" if "A" in source.getbands() else "RGB")
                output = BytesIO()
                normalized.save(output, format="PNG", optimize=True)
                persisted = output.getvalue()
        except (UnidentifiedImageError, OSError) as exc:
            raise ValueError("redacted screenshot is not a valid image") from exc
        evidence_id = str(uuid4())
        relative_path = f"{evidence_id}.png"
        digest = hashlib.sha256(persisted).hexdigest()
        self._atomic_write(relative_path, persisted)
        captured_at = datetime.now(timezone.utc)
        return EvidenceRecord(
            evidence_id=evidence_id,
            attempt_id=attempt_id,
            artifact_type=ArtifactType.REDACTED_SCREENSHOT,
            outcome_status=outcome_status,
            source_url=source_url,
            public_phone_route=public_phone_route,
            captured_at=captured_at,
            evidence_hash=digest,
            artifact_path=relative_path,
            redaction_confirmed=True,
        )

    def delete(self, relative_path: str) -> None:
        path = self.root / relative_path
        if path.parent.resolve() != self.root.resolve():
            return
        path.unlink(missing_ok=True)

    def _atomic_write(self, relative_path: str, contents: bytes) -> None:
        destination = self.root / relative_path
        temporary = self.root / f".{relative_path}.tmp"
        temporary.write_bytes(contents)
        os.replace(temporary, destination)

