"""Альтернативная реализация DatasetCatalog для тестов и демо без БД."""
from __future__ import annotations


class InMemoryDatasetCatalog:
    def __init__(self, dataset_ids: set[int]) -> None:
        self._ids = set(dataset_ids)

    def exists(self, dataset_id: int) -> bool:
        return dataset_id in self._ids
