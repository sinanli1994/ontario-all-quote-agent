from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_profile_is_ciphertext_and_can_be_deleted(
    client: TestClient, settings: Settings, synthetic_profile
):
    response = client.post("/api/v1/profile", json=synthetic_profile)
    assert response.status_code == 200
    database_bytes = settings.database_path.read_bytes()
    for sentinel in (
        b"SYNTHETIC PERSON ALPHA",
        b"SYNTH-LIC-0001",
        b"999 Synthetic Avenue",
        b"SYNTHETICVIN00001",
    ):
        assert sentinel not in database_bytes
    assert client.delete("/api/v1/profile").json() == {"deleted": True}
    assert client.get("/api/v1/profile/status").json()["configured"] is False


def test_wrong_encryption_key_fails_closed(settings, synthetic_profile, consent):
    with TestClient(create_app(settings)) as first:
        assert first.post("/api/v1/profile", json=synthetic_profile).status_code == 200
    wrong_settings = settings.model_copy(
        update={"profile_encryption_key": Fernet.generate_key().decode("ascii")}
    )
    with TestClient(create_app(wrong_settings), raise_server_exceptions=True) as second:
        try:
            second.post("/api/v1/sessions", json={"consent": consent})
        except RuntimeError as exc:
            assert "cannot be decrypted" in str(exc)
        else:
            raise AssertionError("a wrong encryption key must fail closed")

