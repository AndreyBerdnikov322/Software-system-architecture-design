"""API Controllers (FR-14): тонкий слой HTTP → сервис. Бизнес-логики здесь нет."""
from __future__ import annotations

from collections.abc import Iterator

from fastapi import APIRouter, Depends, Header, Request

from ..application.experiment_service import ExperimentService
from ..domain.models import Principal, Role
from .schemas import ExperimentRequest, ExperimentResponse

router = APIRouter()


def current_user(request: Request, authorization: str | None = Header(default=None)) -> Principal:
    guard = request.app.state.container.guard
    return guard.require(guard.authenticate(authorization), Role.USER)


def experiment_service(request: Request) -> Iterator[ExperimentService]:
    container = request.app.state.container
    with container.session_factory() as session:  # одна сессия = одна транзакция запроса
        yield container.build_experiment_service(session)


@router.post("/experiments", status_code=201, response_model=ExperimentResponse)
def submit_experiment(body: ExperimentRequest,
                      principal: Principal = Depends(current_user),
                      service: ExperimentService = Depends(experiment_service)) -> ExperimentResponse:
    return ExperimentResponse.from_domain(service.submit(principal, body.to_domain()))
