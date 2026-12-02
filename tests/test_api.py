"""Tests for the web endpoints in main.py, using FastAPI's test client (no real server needed)."""
import pytest
from fastapi.testclient import TestClient

from main import app


@pytest.fixture
def client():
    return TestClient(app)


def start(client, order_id="1002", reason="I changed my mind", amount=2999):
    return client.post("/refunds", json={"order_id": order_id, "reason": reason, "amount": amount})


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_post_small_refund_completes(client):
    response = start(client, "1001", "It arrived broken", 99)
    assert response.status_code == 201
    assert response.json()["status"] == "completed"


def test_full_review_flow(client):
    # 1. A big refund is created and pauses
    run = start(client).json()
    assert run["status"] == "pending_review"

    # 2. It shows up in the pending list
    pending = client.get("/refunds/pending").json()
    assert [r["run_id"] for r in pending] == [run["run_id"]]

    # 3. A reviewer edits it
    response = client.post(f"/refunds/{run['run_id']}/decision",
                           json={"action": "edit", "reviewer": "Priya", "amount": 900})
    assert response.status_code == 200
    assert response.json()["final_amount"] == 900.0

    # 4. The pending list is empty again, and the audit log has the reviewer's name
    assert client.get("/refunds/pending").json() == []
    actors = [a["actor"] for a in client.get("/audit").json()]
    assert "Priya" in actors


def test_reject_through_the_api(client):
    run = start(client).json()
    response = client.post(f"/refunds/{run['run_id']}/decision",
                           json={"action": "reject", "reviewer": "Sam"})
    assert response.json()["status"] == "rejected"


@pytest.mark.parametrize("body", [
    {"order_id": "1001", "reason": "broken", "amount": -5},   # negative amount
    {"order_id": "1001", "reason": "broken", "amount": 0},    # zero amount
    {"order_id": "1001", "reason": "", "amount": 10},         # empty reason
    {"order_id": "1001", "amount": 10},                       # missing reason
])
def test_bad_refund_requests_are_rejected(client, body):
    assert client.post("/refunds", json=body).status_code == 422


@pytest.mark.parametrize("decision", [
    {"action": "maybe", "reviewer": "Priya"},   # unknown action
    {"action": "approve"},                      # no reviewer name
    {"action": "approve", "reviewer": ""},      # empty reviewer name
    {"action": "edit", "reviewer": "Priya"},    # edit without an amount
])
def test_bad_decisions_are_rejected(client, decision):
    run = start(client).json()
    response = client.post(f"/refunds/{run['run_id']}/decision", json=decision)
    assert response.status_code == 422
    assert client.get(f"/refunds/{run['run_id']}").json()["status"] == "pending_review"


def test_deciding_twice_returns_409(client):
    run = start(client).json()
    url = f"/refunds/{run['run_id']}/decision"
    assert client.post(url, json={"action": "approve", "reviewer": "Priya"}).status_code == 200
    assert client.post(url, json={"action": "approve", "reviewer": "Sam"}).status_code == 409


def test_unknown_refund_returns_404(client):
    response = client.post("/refunds/nope/decision", json={"action": "approve", "reviewer": "Priya"})
    assert response.status_code == 404
    assert client.get("/refunds/nope").status_code == 404


def test_config_never_exposes_the_api_key(client):
    body = client.get("/config").json()
    assert body["threshold"] == 100
    assert "key" not in str(body).lower()
