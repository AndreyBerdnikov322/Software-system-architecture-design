"""Модульные тесты без HTTP и БД: показывают DIP, OCP, LSP и ISP на практике."""
from __future__ import annotations

from datetime import UTC, datetime

import pytest
from conftest import valid_payload

from mlagent.api.schemas import ExperimentRequest
from mlagent.application.audit import AuditLogger
from mlagent.application.experiment_service import ExperimentService
from mlagent.domain.errors import ExperimentRejected, Issue, ValidationFailed
from mlagent.domain.models import Experiment, Principal, Role
from mlagent.domain.validation import (ArchitectureRule, DatasetAvailableRule, QuotaRule, ValidationService)
from mlagent.domain.versioning import ConfigVersioning
from mlagent.infrastructure.catalog import InMemoryDatasetCatalog
from mlagent.infrastructure.db import DatasetRow, create_session_factory
from mlagent.infrastructure.repositories import SqlDatasetCatalog

NOW = datetime(2026, 12, 5, tzinfo=UTC)
CONFIG = ExperimentRequest(**valid_payload()).to_domain()


# ---------- DIP: сервис работает с фейками, без БД и HTTP ----------
class FakeStore:
    def __init__(self): self.items: list[Experiment] = []
    def add(self, e):
        e.id = len(self.items) + 1
        self.items.append(e)
        return e


class FakeUsers:
    def ensure(self, principal): return 7


class FakeTrail:
    def __init__(self): self.entries = []
    def append(self, actor_id, action, target, outcome, details, created_at):
        self.entries.append((actor_id, action, target, outcome))


class FakeTx:
    commits = 0
    def commit(self): self.commits += 1


class FakeOrchestrator:
    def __init__(self): self.started = []
    def start(self, experiment_id): self.started.append(experiment_id)


class FakeQuota:
    def __init__(self, limit): self.limit = limit
    def max_active_experiments(self, owner_id): return self.limit


class FakeCounter:
    def __init__(self, n): self.n = n
    def count_active(self, owner_id): return self.n


def build(rules, store=None):
    store, trail, tx, orch = store or FakeStore(), FakeTrail(), FakeTx(), FakeOrchestrator()
    service = ExperimentService(FakeUsers(), ValidationService(rules), ConfigVersioning(), store,
                                AuditLogger(trail, lambda: NOW), orch, tx, lambda: NOW)
    return service, store, trail, tx, orch


USER = Principal("alice", Role.USER)


def test_service_happy_path_with_fakes():
    service, store, trail, tx, orch = build([ArchitectureRule()])

    e = service.submit(USER, CONFIG)

    assert e.status.value == "accepted" and orch.started == [1] and tx.commits == 1
    assert trail.entries == [(7, "experiment.submit", "experiment:1", "accepted")]


def test_service_rejected_does_not_start_orchestrator():
    rules = [QuotaRule(FakeQuota(2), FakeCounter(2))]
    service, store, trail, tx, orch = build(rules)

    with pytest.raises(ExperimentRejected):
        service.submit(USER, CONFIG)

    assert store.items[0].status.value == "rejected" and orch.started == []


# ---------- OCP: новое правило — новый класс, ValidationService не меняется ----------
class NoGpuForTinyNetRule:
    def check(self, config, owner_id):
        if config.limits.max_gpus > 0 and config.architecture.input_dim < 8:
            return [Issue("limits.max_gpus", "gpu_not_needed", "Для малой сети GPU не нужен")]
        return []


def test_new_rule_plugs_in_without_changing_service():
    service, *_ = build([ArchitectureRule(), NoGpuForTinyNetRule()])

    with pytest.raises(ValidationFailed) as err:
        service.submit(USER, CONFIG)

    assert err.value.issues[0].code == "gpu_not_needed"


# ---------- LSP: обе реализации DatasetCatalog взаимозаменяемы (контрактный тест) ----------
def _sql_catalog():
    sessions = create_session_factory("sqlite://")
    session = sessions()
    session.add(DatasetRow(id=1, name="iris", uri="s3://x", created_at=NOW))
    session.commit()
    return SqlDatasetCatalog(session)


@pytest.fixture(params=["sql", "memory"])
def catalog(request):
    return _sql_catalog() if request.param == "sql" else InMemoryDatasetCatalog({1})


def test_catalog_contract(catalog):
    assert catalog.exists(1) is True
    assert catalog.exists(404) is False  # не исключение и не None


def test_dataset_rule_works_with_any_catalog(catalog):
    assert DatasetAvailableRule(catalog).check(CONFIG, 1) == []


# ---------- Версионирование (DRY / воспроизводимость) ----------
def test_fingerprint_is_stable_and_sensitive():
    v = ConfigVersioning()
    other = ExperimentRequest(**valid_payload(metrics=["accuracy"])).to_domain()

    assert v.fingerprint(CONFIG) == v.fingerprint(ExperimentRequest(**valid_payload()).to_domain())
    assert v.fingerprint(CONFIG) != v.fingerprint(other)


# ---------- SoC: слои не зависят от деталей фреймворков ----------
def test_domain_and_application_do_not_import_frameworks():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "src" / "mlagent"
    forbidden = ("fastapi", "sqlalchemy", "pydantic", "jwt")
    for layer in ("domain", "application"):
        for path in (root / layer).glob("*.py"):
            text = path.read_text(encoding="utf-8")
            for name in forbidden:
                assert f"import {name}" not in text and f"from {name}" not in text, f"{path.name} imports {name}"
