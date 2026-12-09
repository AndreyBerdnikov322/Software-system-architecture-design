"""Доменные исключения. Транспортное представление (HTTP-коды) задаётся в одном месте — api/errors.py."""
from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class IssueKind(StrEnum):
    INVALID = "invalid"      # задание некорректно: 422, ничего не создаётся
    REJECTED = "rejected"    # задание корректно, но отклонено политикой (датасет, квота): 409


@dataclass(frozen=True)
class Issue:
    """Структурированная ошибка с указанием поля (FR-02)."""
    field: str
    code: str
    message: str
    kind: IssueKind = IssueKind.INVALID


class DomainError(Exception):
    """Базовый класс ошибок, которые превращаются в ответ API."""


class InvalidToken(DomainError):
    pass


class Forbidden(DomainError):
    pass


class ValidationFailed(DomainError):
    def __init__(self, issues: list[Issue]) -> None:
        super().__init__("validation failed")
        self.issues = issues


class ExperimentRejected(DomainError):
    def __init__(self, experiment_id: int, issues: list[Issue]) -> None:
        super().__init__("experiment rejected")
        self.experiment_id = experiment_id
        self.issues = issues


class OrchestratorUnavailable(DomainError):
    pass
