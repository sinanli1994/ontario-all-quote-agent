import json
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from uuid import uuid4

from app.database.connection import Database
from app.models.evidence import EvidenceRecord
from app.models.privacy import ConsentInput
from app.models.quote import NormalizedQuote
from app.models.status import MarketStatus


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def iso(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat()


class Repository:
    def __init__(self, database: Database):
        self.database = database

    def save_profile(self, ciphertext: bytes, updated_at: datetime) -> None:
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO private_profile (id, ciphertext, updated_at)
                VALUES (1, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    ciphertext = excluded.ciphertext,
                    updated_at = excluded.updated_at
                """,
                (ciphertext, iso(updated_at)),
            )

    def get_profile_row(self) -> sqlite3.Row | None:
        with self.database.connect() as connection:
            return connection.execute(
                "SELECT ciphertext, updated_at FROM private_profile WHERE id = 1"
            ).fetchone()

    def delete_profile(self) -> bool:
        with self.database.connect() as connection:
            cursor = connection.execute("DELETE FROM private_profile WHERE id = 1")
            return cursor.rowcount > 0

    def create_session(
        self,
        consent: ConsentInput,
        profile_updated_at: str,
        policy_version: str,
    ) -> dict[str, Any]:
        session_id = str(uuid4())
        now = utc_now()
        with self.database.connect() as connection:
            connection.execute(
                "INSERT INTO sessions (id, created_at, profile_updated_at) VALUES (?, ?, ?)",
                (session_id, iso(now), profile_updated_at),
            )
            connection.execute(
                """
                INSERT INTO consents (
                    session_id, policy_version, personal_use_confirmed,
                    truthful_information_confirmed,
                    sensitive_data_handling_acknowledged,
                    no_purchase_or_bind_confirmed, consented_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_id,
                    policy_version,
                    int(consent.personal_use_confirmed),
                    int(consent.truthful_information_confirmed),
                    int(consent.sensitive_data_handling_acknowledged),
                    int(consent.no_purchase_or_bind_confirmed),
                    iso(now),
                ),
            )
        return {"session_id": session_id, "created_at": iso(now)}

    def get_session(self, session_id: str) -> sqlite3.Row | None:
        with self.database.connect() as connection:
            return connection.execute(
                "SELECT id, created_at, profile_updated_at FROM sessions WHERE id = ?",
                (session_id,),
            ).fetchone()

    def create_attempt(self, session_id: str, registry: dict[str, Any]) -> dict[str, Any]:
        attempt_id = str(uuid4())
        now = utc_now()
        snapshot = json.dumps(registry, sort_keys=True, separators=(",", ":"), default=str)
        with self.database.connect() as connection:
            connection.execute(
                """
                INSERT INTO route_attempts (
                    id, session_id, registry_id, registry_snapshot,
                    distinct_rate_source_id, lifecycle, created_at
                ) VALUES (?, ?, ?, ?, ?, 'pending', ?)
                """,
                (
                    attempt_id,
                    session_id,
                    registry["registry_id"],
                    snapshot,
                    registry["distinct_rate_source_id"],
                    iso(now),
                ),
            )
        return {
            "attempt_id": attempt_id,
            "session_id": session_id,
            "registry_id": registry["registry_id"],
            "lifecycle": "pending",
            "created_at": iso(now),
        }

    def get_attempt(self, attempt_id: str) -> dict[str, Any] | None:
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT * FROM route_attempts WHERE id = ?", (attempt_id,)
            ).fetchone()
        return self._attempt_dict(row) if row else None

    def list_attempts(self, session_id: str) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM route_attempts WHERE session_id = ? ORDER BY created_at, id",
                (session_id,),
            ).fetchall()
        return [self._attempt_dict(row) for row in rows]

    @staticmethod
    def _attempt_dict(row: sqlite3.Row) -> dict[str, Any]:
        value = dict(row)
        value["attempt_id"] = value.pop("id")
        value["registry"] = json.loads(value.pop("registry_snapshot"))
        return value

    def add_evidence(self, evidence: EvidenceRecord) -> None:
        with self.database.connect() as connection:
            self._insert_evidence(connection, evidence)

    @staticmethod
    def _insert_evidence(
        connection: sqlite3.Connection, evidence: EvidenceRecord
    ) -> None:
        connection.execute(
            """
            INSERT INTO evidence_records (
                id, attempt_id, artifact_type, outcome_status, source_url,
                public_phone_route, captured_at, evidence_hash, artifact_path,
                redaction_confirmed, structured_outcome_json
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                evidence.evidence_id,
                evidence.attempt_id,
                evidence.artifact_type.value,
                evidence.outcome_status.value if evidence.outcome_status else None,
                evidence.source_url,
                evidence.public_phone_route,
                iso(evidence.captured_at),
                evidence.evidence_hash,
                evidence.artifact_path,
                int(evidence.redaction_confirmed),
                json.dumps(evidence.structured_outcome, sort_keys=True, default=str)
                if evidence.structured_outcome is not None
                else None,
            ),
        )

    def list_evidence(self, attempt_id: str) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            rows = connection.execute(
                "SELECT * FROM evidence_records WHERE attempt_id = ? ORDER BY captured_at, id",
                (attempt_id,),
            ).fetchall()
        records: list[dict[str, Any]] = []
        for row in rows:
            record = dict(row)
            record["evidence_id"] = record.pop("id")
            record["redaction_confirmed"] = bool(record["redaction_confirmed"])
            raw = record.pop("structured_outcome_json")
            record["structured_outcome"] = json.loads(raw) if raw else None
            records.append(record)
        return records

    def complete_attempt(
        self,
        attempt_id: str,
        status: MarketStatus,
        reason_code: str | None,
        evidence: EvidenceRecord,
        quotes: list[NormalizedQuote],
    ) -> None:
        completed_at = utc_now()
        with self.database.connect() as connection:
            row = connection.execute(
                "SELECT lifecycle FROM route_attempts WHERE id = ?", (attempt_id,)
            ).fetchone()
            if row is None:
                raise KeyError("attempt not found")
            if row["lifecycle"] != "pending":
                raise ValueError("attempt is already complete")
            self._insert_evidence(connection, evidence)
            for quote in quotes:
                connection.execute(
                    """
                    INSERT INTO quote_results (
                        id, attempt_id, provider_name, original_premium,
                        billing_period, currency, annual_premium,
                        quote_reference_id, effective_date,
                        expiry_or_guarantee_date,
                        verification_may_change_premium, captured_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        quote.quote_id,
                        attempt_id,
                        quote.provider_name,
                        str(quote.original_premium),
                        quote.billing_period.value,
                        quote.currency,
                        str(quote.annual_premium),
                        quote.quote_reference_id,
                        quote.effective_date.isoformat() if quote.effective_date else None,
                        quote.expiry_or_guarantee_date.isoformat()
                        if quote.expiry_or_guarantee_date
                        else None,
                        int(quote.verification_may_change_premium),
                        iso(quote.captured_at),
                    ),
                )
                for coverage in quote.coverages:
                    connection.execute(
                        """
                        INSERT INTO coverage_items (
                            id, quote_id, code, included, limit_amount, deductible_amount
                        ) VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid4()),
                            quote.quote_id,
                            coverage.code,
                            int(coverage.included)
                            if coverage.included is not None
                            else None,
                            str(coverage.limit_amount)
                            if coverage.limit_amount is not None
                            else None,
                            str(coverage.deductible_amount)
                            if coverage.deductible_amount is not None
                            else None,
                        ),
                    )
            cursor = connection.execute(
                """
                UPDATE route_attempts
                SET lifecycle = 'complete', outcome_status = ?, reason_code = ?, completed_at = ?
                WHERE id = ? AND lifecycle = 'pending'
                """,
                (status.value, reason_code, iso(completed_at), attempt_id),
            )
            if cursor.rowcount != 1:
                raise ValueError("attempt could not be completed")

    def list_quotes_for_session(self, session_id: str) -> list[dict[str, Any]]:
        with self.database.connect() as connection:
            quote_rows = connection.execute(
                """
                SELECT q.*, a.registry_id, a.outcome_status
                FROM quote_results q
                JOIN route_attempts a ON a.id = q.attempt_id
                WHERE a.session_id = ?
                ORDER BY q.captured_at, q.id
                """,
                (session_id,),
            ).fetchall()
            coverage_rows = connection.execute(
                """
                SELECT c.* FROM coverage_items c
                JOIN quote_results q ON q.id = c.quote_id
                JOIN route_attempts a ON a.id = q.attempt_id
                WHERE a.session_id = ? ORDER BY c.code, c.id
                """,
                (session_id,),
            ).fetchall()
        coverage_by_quote: dict[str, list[dict[str, Any]]] = {}
        for row in coverage_rows:
            item = dict(row)
            item.pop("id")
            item["included"] = (
                bool(item["included"]) if item["included"] is not None else None
            )
            coverage_by_quote.setdefault(item.pop("quote_id"), []).append(item)
        quotes: list[dict[str, Any]] = []
        for row in quote_rows:
            quote = dict(row)
            quote["quote_id"] = quote.pop("id")
            quote["verification_may_change_premium"] = bool(
                quote["verification_may_change_premium"]
            )
            quote["coverages"] = coverage_by_quote.get(quote["quote_id"], [])
            quotes.append(quote)
        return quotes

