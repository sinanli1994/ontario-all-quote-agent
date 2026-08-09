from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings


def quote_payload(
    provider: str,
    premium: str,
    *,
    reference: str,
    effective: str | None,
    coverages: list[dict] | None = None,
):
    return {
        "provider_name": provider,
        "original_premium": premium,
        "billing_period": "monthly",
        "currency": "CAD",
        "coverages": coverages or [],
        "quote_reference_id": reference,
        "effective_date": effective,
        "expiry_or_guarantee_date": "2026-09-15",
        "verification_may_change_premium": True,
    }


def complete(client: TestClient, attempt: dict, payload: dict):
    response = client.post(
        f"/api/v1/attempts/{attempt['attempt_id']}/outcome", json=payload
    )
    assert response.status_code == 200, response.text


def test_full_manual_workflow_and_comparison(
    client: TestClient, settings: Settings, planned_session
):
    session_id, plan = planned_session
    attempts = plan["attempts"]
    public_url = lambda item: item["route_instruction"]["quote_url"]

    comparable = quote_payload(
        "Synthetic Comparable Provider",
        "200.00",
        reference="SYNTH-QUOTE-COMP-1",
        effective="2026-09-01",
        coverages=[
            {
                "code": "third_party_liability",
                "included": True,
                "limit_amount": "2000000",
                "deductible_amount": None,
            },
            {
                "code": "collision",
                "included": True,
                "limit_amount": None,
                "deductible_amount": "1000",
            },
        ],
    )
    complete(
        client,
        attempts[0],
        {
            "status": "quoted_comparable",
            "source_url": public_url(attempts[0]),
            "quotes": [comparable],
        },
    )
    complete(
        client,
        attempts[1],
        {
            "status": "quoted_non_comparable",
            "reason_code": "coverage_terms_incomplete",
            "source_url": public_url(attempts[1]),
            "quotes": [
                quote_payload(
                    "Synthetic Non Comparable Provider",
                    "190.00",
                    reference="SYNTH-QUOTE-NONCOMP-1",
                    effective=None,
                )
            ],
        },
    )
    complete(
        client,
        attempts[2],
        {
            "status": "estimate_only",
            "reason_code": "indicative_price",
            "source_url": public_url(attempts[2]),
            "quotes": [
                quote_payload(
                    "Synthetic Estimate Provider",
                    "180.00",
                    reference="SYNTH-ESTIMATE-1",
                    effective=None,
                )
            ],
        },
    )
    for attempt, status, reason in (
        (attempts[3], "callback_required", "provider_callback_needed"),
        (attempts[4], "manual_handoff", "continue_with_agent"),
        (attempts[5], "ineligible", "synthetic_eligibility_rule"),
    ):
        complete(
            client,
            attempt,
            {
                "status": status,
                "reason_code": reason,
                "source_url": public_url(attempt),
                "quotes": [],
            },
        )

    comparison = client.get(
        f"/api/v1/sessions/{session_id}/comparison"
    ).json()
    assert len(comparison["comparable_quotes"]) == 1
    assert len(comparison["non_comparable_quotes"]) == 1
    assert len(comparison["estimates"]) == 1
    assert len(comparison["market_outcomes"]) == 6
    assert comparison["comparable_quotes"][0]["annual_premium"] == "2400.00"
    assert comparison["comparable_quotes"][0]["quote_reference_id"] == "SYNTH-QUOTE-COMP-1"
    assert comparison["comparable_quotes"][0]["effective_date"] == "2026-09-01"
    assert comparison["comparable_quotes"][0]["expiry_or_guarantee_date"] == "2026-09-15"
    assert comparison["comparable_quotes"][0]["verification_may_change_premium"] is True
    assert {row["coverage_code"] for row in comparison["coverage_matrix"]} == {
        "third_party_liability",
        "collision",
    }
    for attempt in attempts:
        records = client.get(
            f"/api/v1/attempts/{attempt['attempt_id']}/evidence"
        ).json()
        assert records

    evidence_bytes = b"".join(
        path.read_bytes()
        for path in settings.evidence_dir.iterdir()
        if path.is_file()
    )
    assert b"SYNTHETIC PERSON ALPHA" not in evidence_bytes
    assert b"SYNTH-LIC-0001" not in evidence_bytes


def test_outcome_validation_and_immutable_completion(client, planned_session):
    _, plan = planned_session
    attempt = plan["attempts"][0]
    url = attempt["route_instruction"]["quote_url"]
    missing_quote = client.post(
        f"/api/v1/attempts/{attempt['attempt_id']}/outcome",
        json={"status": "quoted_comparable", "source_url": url, "quotes": []},
    )
    assert missing_quote.status_code == 422

    missing_reason = client.post(
        f"/api/v1/attempts/{attempt['attempt_id']}/outcome",
        json={"status": "blocked", "source_url": url, "quotes": []},
    )
    assert missing_reason.status_code == 422

    complete(
        client,
        attempt,
        {
            "status": "unresolved",
            "reason_code": "synthetic_unknown",
            "source_url": url,
            "quotes": [],
        },
    )
    repeated = client.post(
        f"/api/v1/attempts/{attempt['attempt_id']}/outcome",
        json={
            "status": "unresolved",
            "reason_code": "synthetic_unknown",
            "source_url": url,
            "quotes": [],
        },
    )
    assert repeated.status_code == 422

