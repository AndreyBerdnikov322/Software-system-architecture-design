"""Сквозные тесты UC-01: HTTP → контроллер → сервис → правила → репозиторий → БД."""
from __future__ import annotations

from conftest import valid_payload


def test_accepts_valid_task(client, auth, db, orchestrator):
    r = client.post("/experiments", json=valid_payload(), headers=auth)

    assert r.status_code == 201
    body = r.json()
    assert body["status"] == "accepted" and len(body["config_version"]) == 64
    assert [e.status for e in db.experiments()] == ["accepted"]
    assert orchestrator.started == [body["id"]]
    audit = db.audit()
    assert len(audit) == 1 and audit[0].action == "experiment.submit" and audit[0].outcome == "accepted"


def test_identical_configs_share_one_version(client, auth):
    first = client.post("/experiments", json=valid_payload(), headers=auth).json()
    second = client.post("/experiments", json=valid_payload(), headers=auth).json()
    changed = valid_payload()
    changed["hyperparameters"]["seed"] = 7
    third = client.post("/experiments", json=changed, headers=auth).json()

    assert first["config_version"] == second["config_version"] != third["config_version"]


def test_requires_token(client):
    assert client.post("/experiments", json=valid_payload()).status_code == 401


def test_rejects_expired_token(client, make_token):
    headers = {"Authorization": f"Bearer {make_token(expires_in=-10)}"}
    assert client.post("/experiments", json=valid_payload(), headers=headers).status_code == 401


def test_admin_role_is_forbidden(client, make_token, db):
    headers = {"Authorization": f"Bearer {make_token(role='admin')}"}
    assert client.post("/experiments", json=valid_payload(), headers=headers).status_code == 403
    assert db.experiments() == []


def test_invalid_architecture_returns_field_errors(client, auth, db, orchestrator):
    payload = valid_payload()
    payload["architecture"]["hidden_layers"][1] = {"units": 0, "activation": "swish"}

    r = client.post("/experiments", json=payload, headers=auth)

    assert r.status_code == 422
    fields = {i["field"]: i["code"] for i in r.json()["issues"]}
    assert fields == {"architecture.hidden_layers[1].units": "out_of_range",
                      "architecture.hidden_layers[1].activation": "unknown_activation"}
    assert db.experiments() == [] and orchestrator.started == []
    assert db.audit()[0].outcome == "invalid"


def test_schema_error_has_same_shape(client, auth):
    payload = valid_payload()
    del payload["hyperparameters"]["epochs"]

    r = client.post("/experiments", json=payload, headers=auth)

    assert r.status_code == 422
    assert r.json()["issues"][0]["field"] == "hyperparameters.epochs"


def test_unavailable_dataset_is_rejected_and_persisted(client, auth, db, orchestrator):
    r = client.post("/experiments", json=valid_payload(dataset_id=999), headers=auth)

    assert r.status_code == 409
    body = r.json()
    assert body["status"] == "rejected" and body["issues"][0]["code"] == "dataset_unavailable"
    [stored] = db.experiments()
    assert stored.status == "rejected" and stored.reject_reason == "dataset_unavailable"
    assert orchestrator.started == []


def test_quota_exceeded_after_three_active_experiments(client, auth, db):
    for _ in range(3):
        assert client.post("/experiments", json=valid_payload(), headers=auth).status_code == 201

    r = client.post("/experiments", json=valid_payload(), headers=auth)

    assert r.status_code == 409 and r.json()["issues"][0]["code"] == "quota_exceeded"
    assert [e.status for e in db.experiments()].count("rejected") == 1


def test_quota_is_per_user(client, make_token):
    alice = {"Authorization": f"Bearer {make_token('alice')}"}
    bob = {"Authorization": f"Bearer {make_token('bob')}"}
    for _ in range(3):
        client.post("/experiments", json=valid_payload(), headers=alice)

    assert client.post("/experiments", json=valid_payload(), headers=bob).status_code == 201


def test_orchestrator_failure_returns_503_but_keeps_accepted_experiment(client, auth, db, orchestrator):
    orchestrator.fail = True

    r = client.post("/experiments", json=valid_payload(), headers=auth)

    assert r.status_code == 503
    assert [e.status for e in db.experiments()] == ["accepted"]
