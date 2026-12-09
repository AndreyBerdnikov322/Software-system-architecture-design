"""Validation Service (FR-02): набор независимых правил проверки задания.

Каждое правило — отдельный класс с единственным методом check. Новое правило добавляется
новым классом и строкой в сборке (main.py), ValidationService при этом не меняется (OCP).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from .errors import Issue, IssueKind
from .models import ExperimentConfig
from .ports import ActiveExperimentCounter, DatasetCatalog, QuotaProvider

ACTIVATIONS = frozenset({"relu", "tanh", "sigmoid", "gelu"})
OPTIMIZERS = frozenset({"sgd", "adam", "adamw"})
METRICS = frozenset({"accuracy", "f1", "auc", "mse", "mae"})
MAX_HIDDEN_LAYERS = 10
MAX_UNITS = 8192


def _invalid(field_path: str, code: str, message: str) -> Issue:
    return Issue(field_path, code, message, IssueKind.INVALID)


def _rejected(field_path: str, code: str, message: str) -> Issue:
    return Issue(field_path, code, message, IssueKind.REJECTED)


class Rule(Protocol):
    def check(self, config: ExperimentConfig, owner_id: int) -> list[Issue]: ...


class ArchitectureRule:
    """Совместимость архитектуры: только MLP (WN-01), разумные размеры слоёв и активации."""

    def check(self, config: ExperimentConfig, owner_id: int) -> list[Issue]:
        arch, issues = config.architecture, []
        if arch.input_dim < 1:
            issues.append(_invalid("architecture.input_dim", "must_be_positive", "Размерность входа должна быть ≥ 1"))
        if arch.output_dim < 1:
            issues.append(_invalid("architecture.output_dim", "must_be_positive", "Размерность выхода должна быть ≥ 1"))
        if not 1 <= len(arch.hidden_layers) <= MAX_HIDDEN_LAYERS:
            issues.append(_invalid("architecture.hidden_layers", "bad_layer_count",
                                   f"Число скрытых слоёв должно быть от 1 до {MAX_HIDDEN_LAYERS}"))
        for i, layer in enumerate(arch.hidden_layers):
            if not 1 <= layer.units <= MAX_UNITS:
                issues.append(_invalid(f"architecture.hidden_layers[{i}].units", "out_of_range",
                                       f"Число нейронов должно быть от 1 до {MAX_UNITS}"))
            if layer.activation not in ACTIVATIONS:
                issues.append(_invalid(f"architecture.hidden_layers[{i}].activation", "unknown_activation",
                                       f"Допустимые активации: {', '.join(sorted(ACTIVATIONS))}"))
        return issues


class HyperparametersRule:
    def check(self, config: ExperimentConfig, owner_id: int) -> list[Issue]:
        hp, issues = config.hyperparameters, []
        if not 0 < hp.learning_rate <= 1:
            issues.append(_invalid("hyperparameters.learning_rate", "out_of_range", "learning_rate должен быть в (0; 1]"))
        if not 1 <= hp.batch_size <= 65536:
            issues.append(_invalid("hyperparameters.batch_size", "out_of_range", "batch_size должен быть от 1 до 65536"))
        if not 1 <= hp.epochs <= 10000:
            issues.append(_invalid("hyperparameters.epochs", "out_of_range", "epochs должен быть от 1 до 10000"))
        if hp.optimizer not in OPTIMIZERS:
            issues.append(_invalid("hyperparameters.optimizer", "unknown_optimizer",
                                   f"Допустимые оптимизаторы: {', '.join(sorted(OPTIMIZERS))}"))
        return issues


class MetricsRule:
    def check(self, config: ExperimentConfig, owner_id: int) -> list[Issue]:
        if not config.metrics:
            return [_invalid("metrics", "empty", "Нужна хотя бы одна метрика")]
        return [_invalid(f"metrics[{i}]", "unknown_metric", f"Допустимые метрики: {', '.join(sorted(METRICS))}")
                for i, name in enumerate(config.metrics) if name not in METRICS]


class LimitsRule:
    def check(self, config: ExperimentConfig, owner_id: int) -> list[Issue]:
        lim, issues = config.limits, []
        if not 0 <= lim.max_gpus <= 8:
            issues.append(_invalid("limits.max_gpus", "out_of_range", "max_gpus должен быть от 0 до 8"))
        if lim.max_ram_gb < 1:
            issues.append(_invalid("limits.max_ram_gb", "must_be_positive", "max_ram_gb должен быть ≥ 1"))
        if lim.max_duration_min < 1:
            issues.append(_invalid("limits.max_duration_min", "must_be_positive", "max_duration_min должен быть ≥ 1"))
        return issues


class DatasetAvailableRule:
    """Датасет должен быть доступен в хранилище (UC-01, альтернативный поток 3a)."""

    def __init__(self, catalog: DatasetCatalog) -> None:
        self._catalog = catalog

    def check(self, config: ExperimentConfig, owner_id: int) -> list[Issue]:
        if self._catalog.exists(config.dataset_id):
            return []
        return [_rejected("dataset_id", "dataset_unavailable", f"Датасет {config.dataset_id} недоступен")]


class QuotaRule:
    """Квота активных экспериментов пользователя (UC-01, альтернативный поток 3b)."""

    def __init__(self, quotas: QuotaProvider, counter: ActiveExperimentCounter) -> None:
        self._quotas = quotas
        self._counter = counter

    def check(self, config: ExperimentConfig, owner_id: int) -> list[Issue]:
        limit = self._quotas.max_active_experiments(owner_id)
        if self._counter.count_active(owner_id) < limit:
            return []
        return [_rejected("owner", "quota_exceeded", f"Превышена квота активных экспериментов ({limit})")]


@dataclass
class ValidationReport:
    invalid: list[Issue] = field(default_factory=list)
    rejected: list[Issue] = field(default_factory=list)


class ValidationService:
    def __init__(self, rules: list[Rule]) -> None:
        self._rules = rules

    def validate(self, config: ExperimentConfig, owner_id: int) -> ValidationReport:
        report = ValidationReport()
        for rule in self._rules:
            for issue in rule.check(config, owner_id):
                (report.invalid if issue.kind is IssueKind.INVALID else report.rejected).append(issue)
        return report
