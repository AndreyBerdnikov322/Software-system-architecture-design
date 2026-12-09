"""Точка сборки (composition root): единственное место, где выбираются реализации портов (DIP)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field

from fastapi import FastAPI
from sqlalchemy.orm import Session, sessionmaker

from .api.controllers import router
from .api.errors import register_error_handlers
from .api.guard import AuthGuard
from .application.audit import AuditLogger
from .application.experiment_service import ExperimentService
from .domain.ports import OrchestratorClient, TokenVerifier
from .domain.validation import (ArchitectureRule, DatasetAvailableRule, HyperparametersRule, LimitsRule,
                                MetricsRule, QuotaRule, ValidationService)
from .domain.versioning import ConfigVersioning
from .infrastructure.db import create_session_factory
from .infrastructure.orchestrator import LoggingOrchestratorClient
from .infrastructure.repositories import (SqlAuditTrail, SqlDatasetCatalog, SqlExperimentRepository,
                                          SqlQuotaProvider, SqlUserDirectory)
from .infrastructure.security import JwtTokenVerifier


@dataclass
class Settings:
    database_url: str = "sqlite://"
    jwt_public_key: str = ""
    jwt_issuer: str = "https://oidc.example.local/realms/center"
    jwt_audience: str = "ml-agent"
    default_quota: int = 3

    @classmethod
    def from_env(cls) -> Settings:
        key_file = os.environ.get("MLAGENT_JWT_PUBLIC_KEY_FILE", "")
        key = open(key_file, encoding="utf-8").read() if key_file else ""
        return cls(database_url=os.environ.get("MLAGENT_DATABASE_URL", "sqlite:///mlagent.db"),
                   jwt_public_key=key,
                   jwt_issuer=os.environ.get("MLAGENT_JWT_ISSUER", cls.jwt_issuer),
                   jwt_audience=os.environ.get("MLAGENT_JWT_AUDIENCE", cls.jwt_audience))


@dataclass
class Container:
    settings: Settings
    session_factory: sessionmaker
    guard: AuthGuard
    orchestrator: OrchestratorClient
    versioning: ConfigVersioning = field(default_factory=ConfigVersioning)

    def build_experiment_service(self, session: Session) -> ExperimentService:
        experiments = SqlExperimentRepository(session)
        validation = ValidationService([
            ArchitectureRule(), HyperparametersRule(), MetricsRule(), LimitsRule(),
            DatasetAvailableRule(SqlDatasetCatalog(session)),
            QuotaRule(SqlQuotaProvider(session, self.settings.default_quota), experiments),
        ])
        return ExperimentService(users=SqlUserDirectory(session), validation=validation,
                                 versioning=self.versioning, experiments=experiments,
                                 audit=AuditLogger(SqlAuditTrail(session)),
                                 orchestrator=self.orchestrator, tx=session)


def create_app(settings: Settings | None = None, orchestrator: OrchestratorClient | None = None,
               verifier: TokenVerifier | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    verifier = verifier or JwtTokenVerifier(settings.jwt_public_key, settings.jwt_issuer, settings.jwt_audience)
    app = FastAPI(title="ML Agent API", version="0.1.0")
    app.state.container = Container(settings=settings, session_factory=create_session_factory(settings.database_url),
                                    guard=AuthGuard(verifier), orchestrator=orchestrator or LoggingOrchestratorClient())
    register_error_handlers(app)
    app.include_router(router)
    return app
