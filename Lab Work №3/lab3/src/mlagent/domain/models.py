"""Предметная область: конфигурация задания на обучение MLP, эксперимент, субъект запроса.

Модуль не зависит ни от FastAPI, ни от SQLAlchemy (чистая предметная область).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class Role(StrEnum):
    USER = "user"
    ADMIN = "admin"


@dataclass(frozen=True)
class Principal:
    """Аутентифицированный субъект: идентификатор в OIDC и роль (A-12, FR-12)."""
    subject: str
    role: Role


@dataclass(frozen=True)
class HiddenLayer:
    units: int
    activation: str


@dataclass(frozen=True)
class Architecture:
    input_dim: int
    hidden_layers: tuple[HiddenLayer, ...]
    output_dim: int


@dataclass(frozen=True)
class Hyperparameters:
    learning_rate: float
    batch_size: int
    epochs: int
    optimizer: str
    seed: int


@dataclass(frozen=True)
class ResourceLimits:
    max_gpus: int
    max_ram_gb: int
    max_duration_min: int


@dataclass(frozen=True)
class ExperimentConfig:
    """Задание на обучение MLP (FR-01): датасет, архитектура, гиперпараметры, метрики, лимиты."""
    dataset_id: int
    architecture: Architecture
    hyperparameters: Hyperparameters
    metrics: tuple[str, ...]
    limits: ResourceLimits


class ExperimentStatus(StrEnum):
    ACCEPTED = "accepted"
    RUNNING = "running"      # выставляет оркестратор; в срезе UC-01 не используется
    REJECTED = "rejected"


# «Активные» эксперименты занимают квоту пользователя
ACTIVE_STATUSES = frozenset({ExperimentStatus.ACCEPTED, ExperimentStatus.RUNNING})


@dataclass
class Experiment:
    owner_id: int
    config: ExperimentConfig
    config_version: str
    status: ExperimentStatus
    created_at: datetime
    reject_reason: str | None = None
    id: int | None = None
