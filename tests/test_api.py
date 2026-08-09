from fastapi.testclient import TestClient


def test_health_and_openapi_have_no_transaction_endpoints(client: TestClient):
    assert client.get("/health").json() == {"status": "ok"}
    paths = " ".join(client.get("/openapi.json").json()["paths"]).lower()
    assert "purchase" not in paths
    assert "payment" not in paths
    assert "bind" not in paths


def test_profile_session_and_human_plan(client, synthetic_profile, consent):
    assert client.get("/api/v1/profile/status").json() == {
        "configured": False,
        "updated_at": None,
    }
    profile_response = client.post("/api/v1/profile", json=synthetic_profile)
    assert profile_response.status_code == 200
    assert profile_response.json()["configured"] is True
    assert "SYNTHETIC PERSON ALPHA" not in profile_response.text

    session = client.post("/api/v1/sessions", json={"consent": consent})
    assert session.status_code == 201
    session_id = session.json()["session_id"]
    plan = client.post(f"/api/v1/sessions/{session_id}/plan").json()
    assert len(plan["attempts"]) == 6
    assert all(item["lifecycle"] == "pending" for item in plan["attempts"])
    assert all(item["status"] is None for item in plan["attempts"])
    assert all("route_instruction" in item for item in plan["attempts"])

    repeated = client.post(f"/api/v1/sessions/{session_id}/plan").json()
    assert [item["attempt_id"] for item in repeated["attempts"]] == [
        item["attempt_id"] for item in plan["attempts"]
    ]


def test_session_requires_profile_and_complete_consent(client, consent):
    response = client.post("/api/v1/sessions", json={"consent": consent})
    assert response.status_code == 409

    incomplete = dict(consent)
    incomplete["truthful_information_confirmed"] = False
    response = client.post("/api/v1/sessions", json={"consent": incomplete})
    assert response.status_code == 422


def test_validation_errors_do_not_echo_sensitive_input(client, synthetic_profile):
    sentinel = "SECRET-VALIDATION-SENTINEL"
    synthetic_profile["vehicle"]["vin"] = sentinel
    response = client.post("/api/v1/profile", json=synthetic_profile)
    assert response.status_code == 422
    assert sentinel not in response.text
    assert "input" not in response.text


def test_registry_exposes_full_market_schema(client):
    markets = client.get("/api/v1/markets").json()
    required = {
        "registry_id",
        "legal_underwriter",
        "insurer_group",
        "brand_or_program",
        "distribution_type",
        "product_scope",
        "distinct_rate_source_id",
        "quote_url",
        "public_phone_route",
        "licensed_intermediary",
        "requirements",
        "automation_notes",
        "status",
        "source_url",
        "last_verified_at",
        "evidence_artifact",
    }
    assert len(markets) == 6
    assert all(required == set(market) for market in markets)
    assert all(market["status"] == "manual_handoff" for market in markets)

