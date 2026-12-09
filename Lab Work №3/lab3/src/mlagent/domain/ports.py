"""Порты (абстракции), которые определяет предметная область, а реализует инфраструктура (DIP).

Интерфейсы узкие и раздельные (ISP): ValidationService видит только DatasetCatalog,
QuotaProvider и ActiveExperimentCounter, но не весь репозиторий.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Protocol

from .models import Experiment, Principal


class TokenVerifier(Protocol):
    def verify(self, token: str) -> Principal:
        """Вернуть субъекта или бросить InvalidToken."""


class DatasetCatalog(Protocol):
    def exists(self, dataset_id: int) -> bool: ...


class QuotaProvider(Protocol):
    def max_active_experiments(self, owner_id: int) -> int: ...


class ActiveExperimentCounter(Protocol):
    def count_active(self, owner_id: int) -> int: ...


class ExperimentStore(Protocol):
    def add(self, experiment: Experiment) -> Experiment:
        """Сохранить эксперимент вместе с версией конфигурации, вернуть его с присвоенным id."""


class UserDirectory(Protocol):
    def ensure(self, principal: Principal) -> int:
        """Вернуть внутренний id пользователя, создав запись при первом обращении."""


class AuditTrail(Protocol):
    """Журнал аудита только на добавление (FR-22): методов изменения и удаления нет."""

    def append(self, actor_id: int | None, action: str, target: str, outcome: str,
               details: dict[str, Any], created_at: datetime) -> None: ...


class OrchestratorClient(Protocol):
    def start(self, experiment_id: int) -> None:
        """Передать оркестратору команду старта; при недоступности бросить OrchestratorUnavailable."""


class Transaction(Protocol):
    def commit(self) -> None: ...
