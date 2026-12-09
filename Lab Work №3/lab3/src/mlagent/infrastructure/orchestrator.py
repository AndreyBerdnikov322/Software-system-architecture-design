"""Orchestrator Client. Сейчас — заглушка с журналированием.

Реальный gRPC-клиент к Agent Orchestrator (ЛР №2) сознательно не реализован (YAGNI): оркестратор
не входит в срез UC-01, а контракт вызова зафиксирован портом OrchestratorClient.
"""
from __future__ import annotations

import logging

log = logging.getLogger(__name__)


class LoggingOrchestratorClient:
    def start(self, experiment_id: int) -> None:
        log.info("orchestrator.start experiment_id=%s", experiment_id)
