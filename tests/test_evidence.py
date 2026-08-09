from io import BytesIO

from fastapi.testclient import TestClient
from PIL import Image, PngImagePlugin

from app.config import Settings


def png_with_metadata(marker: str) -> bytes:
    output = BytesIO()
    info = PngImagePlugin.PngInfo()
    info.add_text("synthetic_test_marker", marker)
    Image.new("RGB", (12, 12), color=(10, 20, 30)).save(
        output, format="PNG", pnginfo=info
    )
    return output.getvalue()


def test_pre_redacted_screenshot_is_reencoded_hashed_and_query_stripped(
    client: TestClient, settings: Settings, planned_session
):
    _, plan = planned_session
    attempt = plan["attempts"][0]
    marker = "SYNTHETIC-METADATA-MUST-BE-STRIPPED"
    source = attempt["route_instruction"]["quote_url"] + "?session=synthetic-secret#step"
    response = client.post(
        f"/api/v1/attempts/{attempt['attempt_id']}/evidence",
        files={"file": ("redacted.png", png_with_metadata(marker), "image/png")},
        data={"redaction_confirmed": "true", "source_url": source},
    )
    assert response.status_code == 201, response.text
    record = response.json()
    assert record["artifact_type"] == "redacted_screenshot"
    assert "?" not in record["source_url"]
    assert "#" not in record["source_url"]
    artifact = settings.evidence_dir / record["artifact_path"]
    assert artifact.exists()
    assert marker.encode() not in artifact.read_bytes()
    assert len(record["evidence_hash"]) == 64
    with Image.open(artifact) as image:
        assert image.info == {}


def test_unconfirmed_or_invalid_screenshot_is_not_stored(
    client: TestClient, settings: Settings, planned_session
):
    _, plan = planned_session
    attempt_id = plan["attempts"][0]["attempt_id"]
    before = set(settings.evidence_dir.iterdir())
    response = client.post(
        f"/api/v1/attempts/{attempt_id}/evidence",
        files={"file": ("raw.png", png_with_metadata("synthetic"), "image/png")},
        data={"redaction_confirmed": "false"},
    )
    assert response.status_code == 422
    assert set(settings.evidence_dir.iterdir()) == before

    response = client.post(
        f"/api/v1/attempts/{attempt_id}/evidence",
        files={"file": ("bad.png", b"not an image", "image/png")},
        data={"redaction_confirmed": "true"},
    )
    assert response.status_code == 422
    assert set(settings.evidence_dir.iterdir()) == before


def test_terminal_outcome_creates_structured_evidence(client, planned_session):
    _, plan = planned_session
    attempt = plan["attempts"][0]
    response = client.post(
        f"/api/v1/attempts/{attempt['attempt_id']}/outcome",
        json={
            "status": "manual_handoff",
            "reason_code": "continue_on_public_site",
            "source_url": attempt["route_instruction"]["quote_url"],
            "quotes": [],
        },
    )
    assert response.status_code == 200, response.text
    records = client.get(
        f"/api/v1/attempts/{attempt['attempt_id']}/evidence"
    ).json()
    assert len(records) == 1
    assert records[0]["artifact_type"] == "structured_outcome"
    assert records[0]["outcome_status"] == "manual_handoff"
    assert records[0]["structured_outcome"]["reason_code"] == "continue_on_public_site"

