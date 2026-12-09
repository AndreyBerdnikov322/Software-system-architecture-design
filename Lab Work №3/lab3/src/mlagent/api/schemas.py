"""Схемы запроса и ответа API (DTO). Диапазоны значений проверяет предметная область, не схема."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict

from ..domain import models as m


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HiddenLayerDto(_Strict):
    units: int
    activation: str


class ArchitectureDto(_Strict):
    input_dim: int
    hidden_layers: list[HiddenLayerDto]
    output_dim: int


class HyperparametersDto(_Strict):
    learning_rate: float
    batch_size: int
    epochs: int
    optimizer: str
    seed: int


class LimitsDto(_Strict):
    max_gpus: int
    max_ram_gb: int
    max_duration_min: int


class ExperimentRequest(_Strict):
    dataset_id: int
    architecture: ArchitectureDto
    hyperparameters: HyperparametersDto
    metrics: list[str]
    limits: LimitsDto

    def to_domain(self) -> m.ExperimentConfig:
        a = self.architecture
        return m.ExperimentConfig(
            dataset_id=self.dataset_id,
            architecture=m.Architecture(a.input_dim, tuple(m.HiddenLayer(l.units, l.activation)
                                                           for l in a.hidden_layers), a.output_dim),
            hyperparameters=m.Hyperparameters(**self.hyperparameters.model_dump()),
            metrics=tuple(self.metrics),
            limits=m.ResourceLimits(**self.limits.model_dump()),
        )


class ExperimentResponse(BaseModel):
    id: int
    status: str
    config_version: str

    @classmethod
    def from_domain(cls, e: m.Experiment) -> ExperimentResponse:
        assert e.id is not None
        return cls(id=e.id, status=e.status.value, config_version=e.config_version)
