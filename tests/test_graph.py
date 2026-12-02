"""Tests for the whole graph: auto refunds, pausing, resuming and restarts."""
import pytest

import config
import database
import graph
from conftest import audit_actions


# ---------- small refunds go straight through ----------

def test_small_refund_is_paid_automatically():
    run = graph.start_refund("1001", "The phone cover arrived broken", 99)

    assert run["status"] == "completed"
    assert run["final_amount"] == 99.0
    assert "refunded ₹99" in run["customer_message"]
    assert [p["amount"] for p in database.list_payments()] == [99.0]
    assert audit_actions(run["run_id"]) == ["requested", "drafted", "auto_approve", "paid"]


def test_small_denied_refund_pays_nothing():
    run = graph.start_refund("1001", "No reason really", 99)
    assert run["status"] == "rejected"
    assert database.list_payments() == []


# ---------- big refunds pause at the gate ----------

def test_big_refund_pauses_for_a_human():
    run = graph.start_refund("1002", "I changed my mind", 2999)

    assert run["status"] == "pending_review"
    assert run["draft_amount"] == 1499.5        # 50% per the rules
    assert database.list_payments() == []       # nothing paid yet
    assert [r["run_id"] for r in database.list_requests("pending_review")] == [run["run_id"]]
    assert audit_actions(run["run_id"]) == ["requested", "drafted", "sent_for_review"]


def test_ai_cannot_skip_review_by_denying_a_big_refund():
    # The rules deny this reason (amount ₹0), but ₹54,990 was asked, so a human must look.
    run = graph.start_refund("1004", "No reason really", 54990)
    assert run["draft_decision"] == "deny"
    assert run["status"] == "pending_review"


def test_threshold_comes_from_config(monkeypatch):
    monkeypatch.setattr(config, "REFUND_THRESHOLD", 5000)
    run = graph.start_refund("1002", "The jacket arrived damaged", 2999)
    assert run["status"] == "completed"   # ₹2,999 is below the new ₹5,000 threshold


# ---------- the human decides ----------

def test_approve_pays_the_drafted_amount():
    run = graph.start_refund("1002", "I changed my mind", 2999)
    done = graph.submit_decision(run["run_id"], "approve", "Priya")

    assert done["status"] == "completed"
    assert done["final_amount"] == 1499.5
    assert [p["amount"] for p in database.list_payments()] == [1499.5]
    assert audit_actions(run["run_id"])[-2:] == ["approved", "paid"]
    assert database.list_audit()[1]["actor"] == "Priya"   # who approved is recorded


def test_edit_pays_the_new_amount_and_reason():
    run = graph.start_refund("1002", "I changed my mind", 2999)
    done = graph.submit_decision(run["run_id"], "edit", "Priya", amount=1000, reason="Agreed by phone.")

    assert done["final_amount"] == 1000.0
    assert "Agreed by phone." in done["customer_message"]
    assert audit_actions(run["run_id"])[-2:] == ["edited", "paid"]


def test_edit_cannot_pay_more_than_was_paid_for_the_order():
    run = graph.start_refund("1002", "I changed my mind", 2999)
    done = graph.submit_decision(run["run_id"], "edit", "Priya", amount=99999)
    assert done["final_amount"] == 2999.0


def test_reject_pays_nothing():
    run = graph.start_refund("1004", "Screen is defective", 54990)
    done = graph.submit_decision(run["run_id"], "reject", "Sam", reason="Damage from a drop.")

    assert done["status"] == "rejected"
    assert database.list_payments() == []
    assert "Damage from a drop." in done["customer_message"]
    assert audit_actions(run["run_id"])[-1] == "rejected"


def test_a_refund_cannot_be_decided_twice():
    run = graph.start_refund("1002", "I changed my mind", 2999)
    graph.submit_decision(run["run_id"], "approve", "Priya")
    with pytest.raises(ValueError):
        graph.submit_decision(run["run_id"], "approve", "Sam")
    assert len(database.list_payments()) == 1   # still only one payment


def test_unknown_refund_id():
    with pytest.raises(LookupError):
        graph.submit_decision("does-not-exist", "approve", "Priya")


def test_the_same_order_is_not_refunded_twice():
    graph.start_refund("1001", "The phone cover arrived broken", 99)
    second = graph.start_refund("1001", "The phone cover arrived broken", 99)
    assert second["final_amount"] == 0
    assert len(database.list_payments()) == 1


# ---------- the checkpointer: a pending refund survives a restart ----------

def test_pending_refund_survives_a_restart(monkeypatch):
    run = graph.start_refund("1002", "I changed my mind", 2999)

    # "Restart": build a brand-new graph with a brand-new database connection.
    # It only knows about the paused run because it was saved in checkpoints.db.
    monkeypatch.setattr(graph, "refund_graph", graph.build_graph())

    done = graph.submit_decision(run["run_id"], "approve", "Priya")
    assert done["status"] == "completed"
    assert done["final_amount"] == 1499.5
