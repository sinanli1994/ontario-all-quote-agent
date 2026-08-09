from datetime import datetime, timezone
from typing import Any

from app.adapters.human import HumanRouteAdapter
from app.database.repositories import Repository
from app.models.evidence import EvidenceRecord
from app.models.market import MarketRegistryRecord
from app.models.privacy import ConsentInput, PrivateProfile, ProfileStatus
from app.models.quote import NormalizedQuote
from app.models.status import MarketStatus, QUOTE_STATUSES
from app.models.workflow import OutcomeSubmission
from app.services.comparison import ComparisonService
from app.services.evidence_store import EvidenceStore
from app.services.intake import IntakeService
from app.services.market_registry import MarketRegistryService
from app.services.quote_normalizer import QuoteNormalizer
from app.services.route_planner import RoutePlanner


class OrchestrationService:
    def __init__(
        self,
        *,
        repository: Repository,
        intake: IntakeService,
        registry: MarketRegistryService,
        evidence_store: EvidenceStore,
        policy_version: str,
    ):
        self.repository = repository
        self.intake = intake
        self.registry = registry
        self.evidence_store = evidence_store
        self.policy_version = policy_version
        self.planner = RoutePlanner()
        self.human_adapter = HumanRouteAdapter()
        self.normalizer = QuoteNormalizer()
        self.comparison_service = ComparisonService(repository)

    def save_profile(self, profile: PrivateProfile) -> ProfileStatus:
        return self.intake.save_profile(profile)

    def profile_status(self) -> ProfileStatus:
        return self.intake.status()

    def delete_profile(self) -> bool:
        return self.intake.delete_profile()

    def create_session(self, consent: ConsentInput) -> dict[str, Any]:
        self.intake.require_profile()
        status = self.intake.status()
        if status.updated_at is None:
            raise LookupError("private profile is not configured")
        return self.repository.create_session(
            consent, status.updated_at.isoformat(), self.policy_version
        )

    def list_markets(self) -> list[dict[str, Any]]:
        return [record.model_dump(mode="json") for record in self.registry.all()]

    def plan_session(self, session_id: str) -> dict[str, Any]:
        if self.repository.get_session(session_id) is None:
            raise KeyError("session not found")
        existing = self.repository.list_attempts(session_id)
        if existing:
            return self.session_summary(session_id)
        for decision in self.planner.plan(self.registry.all()):
            market_data = decision.market.model_dump(mode="json")
            attempt = self.repository.create_attempt(session_id, market_data)
            if decision.immediate_status is not None:
                reason = (
                    "same_distinct_rate_source"
                    if decision.immediate_status == MarketStatus.DUPLICATE_RATE_SOURCE
                    else "registry_status"
                )
                details: dict[str, object] = {
                    "registry_id": decision.market.registry_id,
                    "reason_code": reason,
                }
                if decision.selected_registry_id:
                    details["selected_registry_id"] = decision.selected_registry_id
                self._complete_with_structured_evidence(
                    attempt_id=attempt["attempt_id"],
                    market=decision.market,
                    status=decision.immediate_status,
                    reason_code=reason,
                    captured_at=datetime.now(timezone.utc),
                    structured_outcome=details,
                    quotes=[],
                )
        return self.session_summary(session_id)

    def session_summary(self, session_id: str) -> dict[str, Any]:
        session = self.repository.get_session(session_id)
        if session is None:
            raise KeyError("session not found")
        attempts = self.repository.list_attempts(session_id)
        safe_attempts = []
        for attempt in attempts:
            market = MarketRegistryRecord.model_validate(attempt["registry"])
            entry = {
                "attempt_id": attempt["attempt_id"],
                "registry_id": attempt["registry_id"],
                "brand_or_program": market.brand_or_program,
                "lifecycle": attempt["lifecycle"],
                "status": attempt["outcome_status"],
                "reason_code": attempt["reason_code"],
            }
            if attempt["lifecycle"] == "pending":
                entry["route_instruction"] = self.human_adapter.prepare(market).model_dump()
            safe_attempts.append(entry)
        return {
            "session_id": session_id,
            "created_at": session["created_at"],
            "attempts": safe_attempts,
        }

    def add_redacted_screenshot(
        self,
        *,
        attempt_id: str,
        contents: bytes,
        content_type: str | None,
        redaction_confirmed: bool,
        source_url: str | None,
        public_phone_route: str | None,
    ) -> dict[str, Any]:
        attempt = self._require_attempt(attempt_id)
        market = MarketRegistryRecord.model_validate(attempt["registry"])
        safe_url, safe_phone = self._validate_public_route(
            market, source_url, public_phone_route
        )
        evidence = self.evidence_store.write_redacted_screenshot(
            attempt_id=attempt_id,
            contents=contents,
            content_type=content_type,
            redaction_confirmed=redaction_confirmed,
            source_url=safe_url,
            public_phone_route=safe_phone,
            outcome_status=MarketStatus(attempt["outcome_status"])
            if attempt["outcome_status"]
            else None,
        )
        try:
            self.repository.add_evidence(evidence)
        except Exception:
            self.evidence_store.delete(evidence.artifact_path)
            raise
        return evidence.model_dump(mode="json")

    def list_evidence(self, attempt_id: str) -> list[dict[str, Any]]:
        self._require_attempt(attempt_id)
        return self.repository.list_evidence(attempt_id)

    def complete_outcome(
        self, attempt_id: str, submission: OutcomeSubmission
    ) -> dict[str, Any]:
        attempt = self._require_attempt(attempt_id)
        if attempt["lifecycle"] != "pending":
            raise ValueError("attempt is already complete")
        self._validate_outcome(submission)
        market = MarketRegistryRecord.model_validate(attempt["registry"])
        safe_url, safe_phone = self._validate_public_route(
            market, submission.source_url, submission.public_phone_route
        )
        captured_at = submission.captured_at or datetime.now(timezone.utc)
        normalized = [self.normalizer.normalize(quote) for quote in submission.quotes]
        structured = {
            "registry_id": market.registry_id,
            "reason_code": submission.reason_code,
            "quote_results": [
                {
                    "provider_name": quote.provider_name,
                    "annual_premium": str(quote.annual_premium),
                    "currency": quote.currency,
                    "quote_reference_id": quote.quote_reference_id,
                    "effective_date": quote.effective_date,
                    "expiry_or_guarantee_date": quote.expiry_or_guarantee_date,
                    "verification_may_change_premium": quote.verification_may_change_premium,
                }
                for quote in normalized
            ],
        }
        self._complete_with_structured_evidence(
            attempt_id=attempt_id,
            market=market,
            status=submission.status,
            reason_code=submission.reason_code,
            captured_at=captured_at,
            structured_outcome=structured,
            quotes=normalized,
            source_url=safe_url,
            public_phone_route=safe_phone,
        )
        return self.repository.get_attempt(attempt_id) or {}

    def comparison(self, session_id: str) -> dict[str, Any]:
        return self.comparison_service.build(session_id)

    def _complete_with_structured_evidence(
        self,
        *,
        attempt_id: str,
        market: MarketRegistryRecord,
        status: MarketStatus,
        reason_code: str | None,
        captured_at: datetime,
        structured_outcome: dict[str, object],
        quotes: list[NormalizedQuote],
        source_url: str | None = None,
        public_phone_route: str | None = None,
    ) -> EvidenceRecord:
        source_url = source_url or (
            str(market.quote_url) if market.quote_url else str(market.source_url)
        )
        public_phone_route = public_phone_route or market.public_phone_route
        evidence = self.evidence_store.write_structured(
            attempt_id=attempt_id,
            status=status,
            source_url=source_url,
            public_phone_route=public_phone_route,
            captured_at=captured_at,
            structured_outcome=structured_outcome,
        )
        try:
            self.repository.complete_attempt(
                attempt_id, status, reason_code, evidence, quotes
            )
        except Exception:
            self.evidence_store.delete(evidence.artifact_path)
            raise
        return evidence

    @staticmethod
    def _validate_outcome(submission: OutcomeSubmission) -> None:
        if submission.status in QUOTE_STATUSES and not submission.quotes:
            raise ValueError("this status requires at least one quote result")
        if submission.status not in QUOTE_STATUSES and submission.quotes:
            raise ValueError("this status does not accept quote results")
        if submission.status not in QUOTE_STATUSES and not submission.reason_code:
            raise ValueError("non-quote outcomes require a structured reason code")
        if submission.status == MarketStatus.QUOTED_COMPARABLE:
            for quote in submission.quotes:
                if quote.effective_date is None or not quote.coverages:
                    raise ValueError(
                        "quoted_comparable requires effective dates and coverage details"
                    )

    @staticmethod
    def _validate_public_route(
        market: MarketRegistryRecord,
        source_url: str | None,
        public_phone_route: str | None,
    ) -> tuple[str | None, str | None]:
        allowed_urls = [str(market.source_url)]
        if market.quote_url:
            allowed_urls.append(str(market.quote_url))
        chosen_url = source_url or (str(market.quote_url) if market.quote_url else None)
        safe_url = EvidenceStore.sanitize_public_url(chosen_url, allowed_urls)
        chosen_phone = public_phone_route or market.public_phone_route
        if chosen_phone and chosen_phone != market.public_phone_route:
            raise ValueError("public phone route does not match the market registry")
        return safe_url, chosen_phone

    def _require_attempt(self, attempt_id: str) -> dict[str, Any]:
        attempt = self.repository.get_attempt(attempt_id)
        if attempt is None:
            raise KeyError("attempt not found")
        return attempt
