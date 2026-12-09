"""Experiment Service (FR-01, FR-02): сценарий UC-01 «Отправить задание на обучение».

Сервис только координирует шаги и ничего не знает ни о HTTP, ни о SQL.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

from ..domain.errors import ExperimentRejected, Issue, ValidationFailed
from ..domain.models import Experiment, ExperimentConfig, ExperimentStatus, Principal
from ..domain.ports import ExperimentStore, OrchestratorClient, Transaction, UserDirectory
from ..domain.validation import ValidationService
from ..domain.versioning import ConfigVersioning
from .audit import AuditLogger, utc_now

ACTION_SUBMIT = "experiment.submit"


def _codes(issues: list[Issue]) -> list[str]:
    return [f"{i.field}:{i.code}" for i in issues]


class ExperimentService:
    def __init__(self, users: UserDirectory, validation: ValidationService, versioning: ConfigVersioning,
                 experiments: ExperimentStore, audit: AuditLogger, orchestrator: OrchestratorClient,
                 tx: Transaction, clock: Callable[[], datetime] = utc_now) -> None:
        self._users = users
        self._validation = validation
        self._versioning = versioning
        self._experiments = experiments
        self._audit = audit
        self._orchestrator = orchestrator
        self._tx = tx
        self._clock = clock

    def submit(self, principal: Principal, config: ExperimentConfig) -> Experiment:
        owner_id = self._users.ensure(principal)
        report = self._validation.validate(config, owner_id)

        if report.invalid:  # alt: задание некорректно → 422, эксперимент не создаётся
            self._audit.record(owner_id, ACTION_SUBMIT, "experiment:-", "invalid", {"issues": _codes(report.invalid)})
            self._tx.commit()
            raise ValidationFailed(report.invalid)

        rejected = bool(report.rejected)  # alt: датасет недоступен либо превышена квота → rejected
        experiment = self._experiments.add(Experiment(
            owner_id=owner_id,
            config=config,
            config_version=self._versioning.fingerprint(config),
            status=ExperimentStatus.REJECTED if rejected else ExperimentStatus.ACCEPTED,
            reject_reason="; ".join(i.code for i in report.rejected) or None,
            created_at=self._clock(),
        ))
        assert experiment.id is not None
        self._audit.record(owner_id, ACTION_SUBMIT, f"experiment:{experiment.id}", experiment.status.value,
                           {"config_version": experiment.config_version, "issues": _codes(report.rejected)})
        self._tx.commit()  # эксперимент и запись аудита фиксируются одной транзакцией

        if rejected:
            raise ExperimentRejected(experiment.id, report.rejected)
        self._orchestrator.start(experiment.id)  # команда уходит только после фиксации в БД
        return experiment
