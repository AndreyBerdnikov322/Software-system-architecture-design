from __future__ import annotations

import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mlagent.domain.errors import OrchestratorUnavailable  # noqa: E402
from mlagent.infrastructure.db import AuditRow, DatasetRow, ExperimentRow  # noqa: E402
from mlagent.main import Settings, create_app  # noqa: E402

ISSUER, AUDIENCE = "https://oidc.test/realms/center", "ml-agent"


class RecordingOrchestrator:
    def __init__(self) -> None:
        self.started: list[int] = []
        self.fail = False

    def start(self, experiment_id: int) -> None:
        if self.fail:
            raise OrchestratorUnavailable()
        self.started.append(experiment_id)


@pytest.fixture(scope="session")
def keypair():
    private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem_private = private.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                        serialization.NoEncryption()).decode()
    pem_public = private.public_key().public_bytes(serialization.Encoding.PEM,
                                                   serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    return pem_private, pem_public


@pytest.fixture
def make_token(keypair):
    def _make(subject: str = "alice", role: str = "user", expires_in: int = 3600) -> str:
        claims = {"sub": subject, "role": role, "iss": ISSUER, "aud": AUDIENCE, "exp": int(time.time()) + expires_in}
        return jwt.encode(claims, keypair[0], algorithm="RS256")
    return _make


@pytest.fixture
def orchestrator() -> RecordingOrchestrator:
    return RecordingOrchestrator()


@pytest.fixture
def app(keypair, orchestrator):
    app = create_app(Settings(database_url="sqlite://", jwt_public_key=keypair[1], jwt_issuer=ISSUER,
                              jwt_audience=AUDIENCE, default_quota=3), orchestrator=orchestrator)
    with app.state.container.session_factory() as s:
        s.add(DatasetRow(id=1, name="iris", uri="s3://datasets/iris/v1", created_at=datetime.now(UTC)))
        s.commit()
    return app


@pytest.fixture
def client(app) -> TestClient:
    return TestClient(app)


@pytest.fixture
def auth(make_token):
    return {"Authorization": f"Bearer {make_token()}"}


@pytest.fixture
def db(app):
    """Читает таблицы напрямую: проверяем побочные эффекты запроса."""
    class Db:
        def experiments(self):
            with app.state.container.session_factory() as s:
                return list(s.scalars(select(ExperimentRow)))

        def audit(self):
            with app.state.container.session_factory() as s:
                return list(s.scalars(select(AuditRow).order_by(AuditRow.id)))
    return Db()


def valid_payload(**overrides):
    payload = {
        "dataset_id": 1,
        "architecture": {"input_dim": 4, "hidden_layers": [{"units": 64, "activation": "relu"},
                                                          {"units": 32, "activation": "relu"}], "output_dim": 3},
        "hyperparameters": {"learning_rate": 0.001, "batch_size": 32, "epochs": 50, "optimizer": "adam", "seed": 42},
        "metrics": ["accuracy", "f1"],
        "limits": {"max_gpus": 1, "max_ram_gb": 16, "max_duration_min": 60},
    }
    payload.update(overrides)
    return payload
