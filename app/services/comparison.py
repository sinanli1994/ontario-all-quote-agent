from typing import Any

from app.database.repositories import Repository
from app.models.status import MarketStatus


class ComparisonService:
    def __init__(self, repository: Repository):
        self.repository = repository

    def build(self, session_id: str) -> dict[str, Any]:
        if self.repository.get_session(session_id) is None:
            raise KeyError("session not found")
        attempts = self.repository.list_attempts(session_id)
        quotes = self.repository.list_quotes_for_session(session_id)
        comparable = [
            quote
            for quote in quotes
            if quote["outcome_status"] == MarketStatus.QUOTED_COMPARABLE.value
        ]
        non_comparable = [
            quote
            for quote in quotes
            if quote["outcome_status"] == MarketStatus.QUOTED_NON_COMPARABLE.value
        ]
        estimates = [
            quote
            for quote in quotes
            if quote["outcome_status"] == MarketStatus.ESTIMATE_ONLY.value
        ]
        coverage_codes = sorted(
            {
                coverage["code"]
                for quote in comparable
                for coverage in quote["coverages"]
            }
        )
        matrix = []
        for code in coverage_codes:
            values: dict[str, dict[str, Any] | None] = {}
            for quote in comparable:
                item = next(
                    (coverage for coverage in quote["coverages"] if coverage["code"] == code),
                    None,
                )
                values[quote["quote_id"]] = item
            matrix.append({"coverage_code": code, "quotes": values})
        outcomes = [
            {
                "attempt_id": attempt["attempt_id"],
                "registry_id": attempt["registry_id"],
                "lifecycle": attempt["lifecycle"],
                "status": attempt["outcome_status"],
                "reason_code": attempt["reason_code"],
            }
            for attempt in attempts
        ]
        return {
            "session_id": session_id,
            "comparable_quotes": comparable,
            "non_comparable_quotes": non_comparable,
            "estimates": estimates,
            "market_outcomes": outcomes,
            "coverage_matrix": matrix,
        }

