"""Experiment Repository (SQLAlchemy): адаптеры портов предметной области.

Все адаптеры работают в одной сессии (= одной транзакции запроса).
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..domain.models import ACTIVE_STATUSES, Experiment, Principal
from .db import AuditRow, ConfigRow, DatasetRow, ExperimentRow, QuotaRow, UserRow


class SqlExperimentRepository:
    """Реализует ExperimentStore и ActiveExperimentCounter."""

    def __init__(self, session: Session) -> None:
        self._s = session

    def add(self, experiment: Experiment) -> Experiment:
        config = self._get_or_create_config(experiment)
        row = ExperimentRow(owner_id=experiment.owner_id, dataset_id=experiment.config.dataset_id,
                            config_id=config.id, status=experiment.status.value,
                            reject_reason=experiment.reject_reason, created_at=experiment.created_at)
        self._s.add(row)
        self._s.flush()
        experiment.id = row.id
        return experiment

    def count_active(self, owner_id: int) -> int:
        statuses = [s.value for s in ACTIVE_STATUSES]
        stmt = select(func.count()).select_from(ExperimentRow).where(
            ExperimentRow.owner_id == owner_id, ExperimentRow.status.in_(statuses))
        return self._s.scalar(stmt) or 0

    def _get_or_create_config(self, experiment: Experiment) -> ConfigRow:
        existing = self._s.scalar(select(ConfigRow).where(ConfigRow.content_hash == experiment.config_version))
        if existing:
            return existing  # одинаковая конфигурация хранится один раз (версия = хэш)
        row = ConfigRow(content_hash=experiment.config_version, payload=asdict(experiment.config),
                        created_at=experiment.created_at)
        self._s.add(row)
        self._s.flush()
        return row


class SqlUserDirectory:
    def __init__(self, session: Session) -> None:
        self._s = session

    def ensure(self, principal: Principal) -> int:
        row = self._s.scalar(select(UserRow).where(UserRow.oidc_subject == principal.subject))
        if row is None:
            row = UserRow(oidc_subject=principal.subject, role=principal.role.value)
            self._s.add(row)
            self._s.flush()
        return row.id


class SqlQuotaProvider:
    def __init__(self, session: Session, default_limit: int) -> None:
        self._s = session
        self._default = default_limit

    def max_active_experiments(self, owner_id: int) -> int:
        row = self._s.get(QuotaRow, owner_id)
        return row.max_active_experiments if row else self._default


class SqlDatasetCatalog:
    def __init__(self, session: Session) -> None:
        self._s = session

    def exists(self, dataset_id: int) -> bool:
        return self._s.get(DatasetRow, dataset_id) is not None


class SqlAuditTrail:
    def __init__(self, session: Session) -> None:
        self._s = session

    def append(self, actor_id: int | None, action: str, target: str, outcome: str,
               details: dict[str, Any], created_at: datetime) -> None:
        self._s.add(AuditRow(actor_id=actor_id, action=action, target=target, outcome=outcome,
                             details=details, created_at=created_at))
        self._s.flush()
