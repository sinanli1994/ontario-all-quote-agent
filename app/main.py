from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api import router
from app.config import Settings
from app.database.connection import Database
from app.database.repositories import Repository
from app.database.schema import initialize_schema
from app.services.evidence_store import EvidenceStore
from app.services.intake import IntakeService
from app.services.market_registry import MarketRegistryService
from app.services.orchestration import OrchestrationService


def create_app(settings: Settings | None = None) -> FastAPI:
    application_settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if not application_settings.profile_encryption_key:
            raise RuntimeError("PROFILE_ENCRYPTION_KEY is required")
        database = Database(application_settings.database_path)
        initialize_schema(database)
        repository = Repository(database)
        registry = MarketRegistryService(application_settings.markets_file)
        registry.load()
        intake = IntakeService(
            repository, application_settings.profile_encryption_key
        )
        evidence_store = EvidenceStore(
            application_settings.evidence_dir,
            application_settings.max_evidence_bytes,
            application_settings.max_image_pixels,
        )
        app.state.settings = application_settings
        app.state.orchestration = OrchestrationService(
            repository=repository,
            intake=intake,
            registry=registry,
            evidence_store=evidence_store,
            policy_version=application_settings.consent_policy_version,
        )
        yield

    app = FastAPI(
        title="Ontario All-Quote Agent",
        version="0.1.0",
        lifespan=lifespan,
    )

    @app.exception_handler(RequestValidationError)
    async def sanitized_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = [
            {
                "loc": list(error.get("loc", ())),
                "msg": error.get("msg", "validation error"),
                "type": error.get("type", "value_error"),
            }
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": errors})

    app.include_router(router)
    return app


app = create_app()

