"""Audit Logger (FR-22): единственное место, где формируется запись аудита."""
from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from ..domain.ports import AuditTrail


def utc_now() -> datetime:
    return datetime.now(UTC)


class AuditLogger:
    def __init__(self, trail: AuditTrail, clock: Callable[[], datetime] = utc_now) -> None:
        self._trail = trail
        self._clock = clock

    def record(self, actor_id: int | None, action: str, target: str, outcome: str,
               details: dict[str, Any] | None = None) -> None:
        self._trail.append(actor_id, action, target, outcome, details or {}, self._clock())
