"""Tests for the web endpoints in main.py, using FastAPI's test client (no real server needed).

The test reviewer accounts (priya and sam) are set in conftest.py.
"""
import pytest
from fastapi.testclient import TestClient

import auth
import config
import database
from main import app


@pytest.fixture
def client():
    return TestClient(app)


def signed_in(username):
    """Request headers for a signed-in reviewer (skips the slow password check)."""
    return {"Authorization": f"Bearer {auth.make_token(username)}"}


PRIYA = signed_in("priya")
SAM = signed_in("sam")


def start(client, order_id="1002", reason="I changed my mind", amount=2999, headers=None):
    return client.post("/refunds", json={"order_id": order_id, "reason": reason, "amount": amount},
                       headers=headers)


def decide(client, run_id, headers, **decision):
    return client.post(f"/refunds/{run_id}/decision", json=decision, headers=headers)


# ---------------------------------------------------------------------------
# Public endpoints
# ---------------------------------------------------------------------------
def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_post_small_refund_completes(client):
    response = start(client, "1001", "It arrived broken", 99)
    assert response.status_code == 201
    assert response.json()["status"] == "completed"


def test_customer_gets_a_short_answer_without_the_agent_notes(client):
    body = start(client).json()
    assert body["status"] == "pending_review"
    assert "draft_amount" not in body and "draft_reason" not in body


def test_customer_can_check_status_with_the_reference(client):
    run = start(client).json()
    status = client.get(f"/refunds/{run['run_id']}/status")
    assert status.status_code == 200
    assert status.json()["status"] == "pending_review"
    assert "draft_reason" not in status.json()
    assert client.get("/refunds/nope/status").status_code == 404


def test_config_never_exposes_the_api_key_or_passwords(client):
    body = client.get("/config").json()
    assert body["threshold"] == 100
    assert body["reviewers_configured"] is True
    assert "key" not in str(body).lower()
    assert "test-pass" not in str(body)


# ---------------------------------------------------------------------------
# Signing in
# ---------------------------------------------------------------------------
def test_login_with_the_right_password(client):
    response = client.post("/login", json={"username": "Priya", "password": "test-pass-priya"})
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Priya (Finance)"
    assert "password" not in str(body) and "hash" not in body

    me = client.get("/me", headers={"Authorization": f"Bearer {body['token']}"})
    assert me.json() == {"username": "priya", "name": "Priya (Finance)"}


@pytest.mark.parametrize("username, password", [
    ("priya", "wrong-password"),        # wrong password
    ("nobody", "test-pass-priya"),      # unknown user
    ("sam", "test-pass-priya"),         # someone else's password
])
def test_login_with_wrong_details_returns_401(client, username, password):
    response = client.post("/login", json={"username": username, "password": password})
    assert response.status_code == 401
    assert "token" not in response.json()


@pytest.mark.parametrize("method, path", [
    ("get", "/refunds/pending"),
    ("get", "/refunds"),
    ("get", "/audit"),
    ("get", "/orders"),
    ("get", "/stats"),
    ("get", "/me"),
])
def test_reviewer_pages_need_a_sign_in(client, method, path):
    assert getattr(client, method)(path).status_code == 401


def test_deciding_needs_a_sign_in(client):
    run = start(client).json()
    assert decide(client, run["run_id"], headers=None, action="approve").status_code == 401
    assert client.get(f"/refunds/{run['run_id']}/status").json()["status"] == "pending_review"


@pytest.mark.parametrize("token", [
    "not-a-token",
    auth.make_token("priya", hours=-1),                    # expired
    auth.make_token("priya")[:-4] + "abcd",                # signature changed
    auth.make_token("someone-who-is-not-a-reviewer"),      # account doesn't exist
])
def test_bad_tokens_are_refused(client, token):
    assert client.get("/refunds/pending", headers={"Authorization": f"Bearer {token}"}).status_code == 401


# ---------------------------------------------------------------------------
# Reviewing
# ---------------------------------------------------------------------------
def test_full_review_flow(client):
    # 1. A customer asks for a big refund and it pauses
    run = start(client).json()
    assert run["status"] == "pending_review"

    # 2. It shows up in the pending list
    pending = client.get("/refunds/pending", headers=PRIYA).json()
    assert [r["run_id"] for r in pending] == [run["run_id"]]

    # 3. Priya edits it
    response = decide(client, run["run_id"], PRIYA, action="edit", amount=900)
    assert response.status_code == 200
    assert response.json()["final_amount"] == 900.0

    # 4. The pending list is empty again, and the audit log has Priya's account name
    assert client.get("/refunds/pending", headers=PRIYA).json() == []
    actors = [a["actor"] for a in client.get("/audit", headers=PRIYA).json()]
    assert "Priya (Finance)" in actors


def test_audit_uses_the_signed_in_name_not_a_typed_one(client):
    run = start(client).json()
    decide(client, run["run_id"], SAM, action="approve", reviewer="Someone Else")
    actors = [a["actor"] for a in client.get("/audit", headers=SAM).json()]
    assert "Sam (Finance)" in actors
    assert "Someone Else" not in actors


def test_reject_through_the_api(client):
    run = start(client).json()
    response = decide(client, run["run_id"], SAM, action="reject")
    assert response.json()["status"] == "rejected"


def test_reviewer_cannot_decide_a_refund_they_entered(client):
    # Priya types a request in for a customer...
    run = start(client, headers=PRIYA).json()
    assert run["requested_by"] == "priya"
    # ...so she can't approve it herself (403), but Sam can.
    response = decide(client, run["run_id"], PRIYA, action="approve")
    assert response.status_code == 403
    assert decide(client, run["run_id"], SAM, action="approve").status_code == 200


@pytest.mark.parametrize("body", [
    {"order_id": "1001", "reason": "broken", "amount": -5},   # negative amount
    {"order_id": "1001", "reason": "broken", "amount": 0},    # zero amount
    {"order_id": "1001", "reason": "", "amount": 10},         # empty reason
    {"order_id": "1001", "amount": 10},                       # missing reason
])
def test_bad_refund_requests_are_rejected(client, body):
    assert client.post("/refunds", json=body).status_code == 422


@pytest.mark.parametrize("decision", [
    {"action": "maybe"},   # unknown action
    {},                    # no action
    {"action": "edit"},    # edit without an amount
])
def test_bad_decisions_are_rejected(client, decision):
    run = start(client).json()
    response = decide(client, run["run_id"], PRIYA, **decision)
    assert response.status_code == 422
    assert client.get(f"/refunds/{run['run_id']}", headers=PRIYA).json()["status"] == "pending_review"


def test_deciding_twice_returns_409(client):
    run = start(client).json()
    assert decide(client, run["run_id"], PRIYA, action="approve").status_code == 200
    assert decide(client, run["run_id"], SAM, action="approve").status_code == 409


def test_unknown_refund_returns_404(client):
    assert decide(client, "nope", PRIYA, action="approve").status_code == 404
    assert client.get("/refunds/nope", headers=PRIYA).status_code == 404


# ---------------------------------------------------------------------------
# The REVIEWERS setting
# ---------------------------------------------------------------------------
def test_reviewers_setting_is_read_and_passwords_are_not_kept():
    accounts = auth.load_reviewers(" ana:secret-1:Ana (Finance) , ben:secret-2:Ben ")
    assert set(accounts) == {"ana", "ben"}
    assert accounts["ana"]["name"] == "Ana (Finance)"
    assert "secret-1" not in str(accounts)


def test_a_badly_written_reviewers_setting_fails_without_showing_the_password():
    with pytest.raises(ValueError) as error:
        auth.load_reviewers("ana-without-a-name:secret-1")
    assert "secret-1" not in str(error.value)


# ---------------------------------------------------------------------------
# Creating an account
# ---------------------------------------------------------------------------
NEW = {"name": "Asha Manager", "username": "Asha", "password": "a-good-password"}


def test_signup_then_login_and_decide(client):
    created = client.post("/signup", json=NEW)
    assert created.status_code == 201
    assert created.json()["username"] == "asha" and "password" not in created.text

    login = client.post("/login", json={"username": "asha", "password": NEW["password"]})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['token']}"}
    run_id = start(client).json()["run_id"]
    assert decide(client, run_id, headers, action="approve").status_code == 200
    approved = [a for a in client.get("/audit", headers=headers).json() if a["action"] == "approved"]
    assert approved[0]["actor"] == "Asha Manager"


def test_signup_keeps_only_a_password_hash(client):
    client.post("/signup", json=NEW)
    row = database.get_reviewer("asha")
    assert NEW["password"].encode() not in row["password_hash"] + row["salt"]


@pytest.mark.parametrize("change", [
    {"username": "PRIYA"},                 # an account from the REVIEWERS setting
    {"name": "priya  (finance)"},          # would look like Priya in the audit log
])
def test_signup_cannot_copy_an_existing_reviewer(client, change):
    assert client.post("/signup", json={**NEW, **change}).status_code == 409


@pytest.mark.parametrize("change", [{"username": "ASHA", "name": "Other"}, {"username": "other", "name": "asha manager"}])
def test_signup_twice_returns_409_and_keeps_the_first_password(client, change):
    client.post("/signup", json=NEW)
    assert client.post("/signup", json={**NEW, **change, "password": "another-password"}).status_code == 409
    assert auth.check_login("asha", NEW["password"])


@pytest.mark.parametrize("change", [
    {"password": "short"}, {"username": "a b"}, {"username": ""}, {"name": " "},
    {"name": "System"}, {"name": "Agent (claude)"},
])
def test_bad_signups_are_rejected(client, change):
    assert client.post("/signup", json={**NEW, **change}).status_code == 422


def test_signup_can_be_turned_off(client, monkeypatch):
    monkeypatch.setattr(config, "ALLOW_SIGNUP", False)
    assert client.post("/signup", json=NEW).status_code == 403
    assert client.get("/config").json()["signup_enabled"] is False


def test_resetting_the_demo_keeps_accounts(client):
    client.post("/signup", json=NEW)
    run_id = start(client).json()["run_id"]
    database.clear_all_data(keep_accounts=True)
    assert database.get_request(run_id) is None
    assert auth.check_login("asha", NEW["password"])
