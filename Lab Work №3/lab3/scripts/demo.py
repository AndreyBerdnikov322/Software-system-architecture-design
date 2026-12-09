"""Демо UC-01 без внешних сервисов: генерирует ключ, поднимает приложение в памяти и
выполняет три сценария (принято / ошибка валидации / отклонено). Запуск: python scripts/demo.py"""
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from mlagent.infrastructure.db import DatasetRow  # noqa: E402
from mlagent.main import Settings, create_app  # noqa: E402

ISS, AUD = "https://oidc.demo/realms/center", "ml-agent"
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                            serialization.NoEncryption())
public = key.public_key().public_bytes(serialization.Encoding.PEM,
                                       serialization.PublicFormat.SubjectPublicKeyInfo).decode()
token = jwt.encode({"sub": "alice", "role": "user", "iss": ISS, "aud": AUD, "exp": int(time.time()) + 600},
                   private, algorithm="RS256")

app = create_app(Settings(database_url="sqlite://", jwt_public_key=public, jwt_issuer=ISS, jwt_audience=AUD))
with app.state.container.session_factory() as s:
    s.add(DatasetRow(id=1, name="iris", uri="s3://datasets/iris/v1", created_at=datetime.now(UTC)))
    s.commit()

task = {"dataset_id": 1,
        "architecture": {"input_dim": 4, "hidden_layers": [{"units": 64, "activation": "relu"}], "output_dim": 3},
        "hyperparameters": {"learning_rate": 0.001, "batch_size": 32, "epochs": 50, "optimizer": "adam", "seed": 42},
        "metrics": ["accuracy"], "limits": {"max_gpus": 1, "max_ram_gb": 16, "max_duration_min": 60}}
bad = json.loads(json.dumps(task))
bad["architecture"]["hidden_layers"][0]["activation"] = "swish"
missing = {**task, "dataset_id": 404}

client, headers = TestClient(app), {"Authorization": f"Bearer {token}"}
for title, body in [("1. Корректное задание", task), ("2. Неизвестная активация", bad),
                    ("3. Датасет недоступен", missing)]:
    r = client.post("/experiments", json=body, headers=headers)
    print(f"{title}\n  HTTP {r.status_code}\n  {json.dumps(r.json(), ensure_ascii=False)}\n")
print("4. Без токена\n  HTTP", client.post("/experiments", json=task).status_code)
