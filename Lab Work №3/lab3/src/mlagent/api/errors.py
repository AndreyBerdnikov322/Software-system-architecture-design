"""Единая точка преобразования ошибок в HTTP-ответы (DRY): контроллеры не содержат try/except."""
from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from ..domain.errors import (DomainError, ExperimentRejected, Forbidden, InvalidToken, Issue,
                             OrchestratorUnavailable, ValidationFailed)


def _issues(issues: list[Issue]) -> list[dict[str, str]]:
    return [{"field": i.field, "code": i.code, "message": i.message} for i in issues]


def _body(exc: DomainError) -> tuple[int, dict]:
    if isinstance(exc, InvalidToken):
        return 401, {"error": "unauthorized"}
    if isinstance(exc, Forbidden):
        return 403, {"error": "forbidden"}
    if isinstance(exc, ValidationFailed):
        return 422, {"error": "validation_failed", "issues": _issues(exc.issues)}
    if isinstance(exc, ExperimentRejected):
        return 409, {"error": "experiment_rejected", "experiment_id": exc.experiment_id,
                     "status": "rejected", "issues": _issues(exc.issues)}
    if isinstance(exc, OrchestratorUnavailable):
        return 503, {"error": "orchestrator_unavailable"}
    return 500, {"error": "internal_error"}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def _domain(_: Request, exc: DomainError) -> JSONResponse:
        status, body = _body(exc)
        return JSONResponse(body, status_code=status)

    @app.exception_handler(RequestValidationError)
    async def _schema(_: Request, exc: RequestValidationError) -> JSONResponse:
        issues = [Issue(".".join(str(p) for p in e["loc"][1:]) or "body", e["type"], e["msg"])
                  for e in exc.errors()]
        status, body = _body(ValidationFailed(issues))
        return JSONResponse(body, status_code=status)
