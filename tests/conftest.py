from pathlib import Path
from typing import Any

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_path=tmp_path / "test.db",
        markets_file=Path(__file__).parents[1] / "data" / "markets.json",
        evidence_dir=tmp_path / "evidence",
        profile_encryption_key=Fernet.generate_key().decode("ascii"),
        max_evidence_bytes=100_000,
        max_image_pixels=1_000_000,
    )


@pytest.fixture
def client(settings: Settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client


@pytest.fixture
def synthetic_profile() -> dict[str, Any]:
    return {
        "driver": {
            "legal_name": "SYNTHETIC PERSON ALPHA",
            "date_of_birth": "1990-01-01",
            "licence_number": "SYNTH-LIC-0001",
            "licence_class": "G",
            "first_licensed_date": "2010-01-01",
            "gender": "synthetic",
            "marital_status": "single",
            "email": "synthetic@example.invalid",
            "phone": "555-0100",
            "current_insurer": "Synthetic Mutual",
            "continuous_insurance_years": 10,
            "claims": [],
            "convictions": [],
        },
        "address": {
            "street": "999 Synthetic Avenue",
            "unit": None,
            "city": "Testville",
            "province": "ON",
            "postal_code": "A1A 1A1",
        },
        "vehicle": {
            "vin": "SYNTHETICVIN00001",
            "year": 2024,
            "make": "Synthetic",
            "model": "Model One",
            "ownership": "owned",
            "primary_use": "commute",
            "annual_km": 12000,
            "commute_km": 15,
        },
        "coverage": {
            "effective_date": "2026-09-01",
            "liability_limit": 2000000,
            "collision": True,
            "comprehensive": True,
            "collision_deductible": 1000,
            "comprehensive_deductible": 500,
        },
    }


@pytest.fixture
def consent() -> dict[str, Any]:
    return {
        "personal_use_confirmed": True,
        "truthful_information_confirmed": True,
        "sensitive_data_handling_acknowledged": True,
        "no_purchase_or_bind_confirmed": True,
    }


@pytest.fixture
def planned_session(client: TestClient, synthetic_profile, consent):
    assert client.post("/api/v1/profile", json=synthetic_profile).status_code == 200
    session_response = client.post("/api/v1/sessions", json={"consent": consent})
    assert session_response.status_code == 201
    session_id = session_response.json()["session_id"]
    plan = client.post(f"/api/v1/sessions/{session_id}/plan")
    assert plan.status_code == 200
    return session_id, plan.json()

