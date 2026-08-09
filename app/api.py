from typing import Annotated, Any

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status

from app.models.privacy import PrivateProfile
from app.models.workflow import OutcomeSubmission, SessionCreate
from app.services.orchestration import OrchestrationService


router = APIRouter()


def service(request: Request) -> OrchestrationService:
    return request.app.state.orchestration


def translate_error(exc: Exception) -> HTTPException:
    if isinstance(exc, KeyError):
        return HTTPException(status_code=404, detail=str(exc.args[0]))
    if isinstance(exc, LookupError):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=422, detail=str(exc))
    raise exc


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/api/v1/profile")
def save_profile(profile: PrivateProfile, request: Request) -> dict[str, Any]:
    return service(request).save_profile(profile).model_dump(mode="json")


@router.get("/api/v1/profile/status")
def profile_status(request: Request) -> dict[str, Any]:
    return service(request).profile_status().model_dump(mode="json")


@router.delete("/api/v1/profile")
def delete_profile(request: Request) -> dict[str, bool]:
    return {"deleted": service(request).delete_profile()}


@router.post("/api/v1/sessions", status_code=status.HTTP_201_CREATED)
def create_session(payload: SessionCreate, request: Request) -> dict[str, Any]:
    try:
        return service(request).create_session(payload.consent)
    except Exception as exc:
        raise translate_error(exc) from exc


@router.get("/api/v1/markets")
def markets(request: Request) -> list[dict[str, Any]]:
    return service(request).list_markets()


@router.post("/api/v1/sessions/{session_id}/plan")
def plan(session_id: str, request: Request) -> dict[str, Any]:
    try:
        return service(request).plan_session(session_id)
    except Exception as exc:
        raise translate_error(exc) from exc


@router.get("/api/v1/sessions/{session_id}")
def session_summary(session_id: str, request: Request) -> dict[str, Any]:
    try:
        return service(request).session_summary(session_id)
    except Exception as exc:
        raise translate_error(exc) from exc


@router.post("/api/v1/attempts/{attempt_id}/evidence", status_code=201)
async def upload_evidence(
    attempt_id: str,
    request: Request,
    file: Annotated[UploadFile, File()],
    redaction_confirmed: Annotated[bool, Form()],
    source_url: Annotated[str | None, Form()] = None,
    public_phone_route: Annotated[str | None, Form()] = None,
) -> dict[str, Any]:
    limit = request.app.state.settings.max_evidence_bytes
    contents = await file.read(limit + 1)
    try:
        return service(request).add_redacted_screenshot(
            attempt_id=attempt_id,
            contents=contents,
            content_type=file.content_type,
            redaction_confirmed=redaction_confirmed,
            source_url=source_url,
            public_phone_route=public_phone_route,
        )
    except Exception as exc:
        raise translate_error(exc) from exc


@router.get("/api/v1/attempts/{attempt_id}/evidence")
def evidence(attempt_id: str, request: Request) -> list[dict[str, Any]]:
    try:
        return service(request).list_evidence(attempt_id)
    except Exception as exc:
        raise translate_error(exc) from exc


@router.post("/api/v1/attempts/{attempt_id}/outcome")
def complete_outcome(
    attempt_id: str, payload: OutcomeSubmission, request: Request
) -> dict[str, Any]:
    try:
        return service(request).complete_outcome(attempt_id, payload)
    except Exception as exc:
        raise translate_error(exc) from exc


@router.get("/api/v1/sessions/{session_id}/comparison")
def comparison(session_id: str, request: Request) -> dict[str, Any]:
    try:
        return service(request).comparison(session_id)
    except Exception as exc:
        raise translate_error(exc) from exc

