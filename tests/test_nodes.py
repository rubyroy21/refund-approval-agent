"""Tests for the individual graph steps in nodes.py (no graph, no server)."""
from types import SimpleNamespace

import pytest

import config
import database
import nodes


def make_state(order_id="1001", reason="It arrived broken", amount=99.0):
    return {"run_id": "test-run", "order_id": order_id,
            "customer_reason": reason, "requested_amount": amount}


def run_intake_and_assess(**kwargs):
    state = make_state(**kwargs)
    state.update(nodes.intake(state))
    state.update(nodes.assess(state))
    return state


# ---------- intake ----------

def test_intake_finds_the_order():
    result = nodes.intake(make_state("1002"))
    assert result["error"] is None
    assert result["order"]["product"] == "Winter jacket"
    assert result["refundable_amount"] == 2999.0


def test_intake_reports_a_missing_order():
    result = nodes.intake(make_state("9999"))
    assert result["order"] is None
    assert "not found" in result["error"]


def test_intake_subtracts_money_already_refunded():
    database.record_payment("earlier-run", "1002", 1000.0, "earlier refund")
    assert nodes.intake(make_state("1002"))["refundable_amount"] == 1999.0


# ---------- assess (offline rules) ----------

@pytest.mark.parametrize("reason, decision", [
    ("The screen arrived broken", "approve"),
    ("Wrong item in the box", "approve"),
    ("Delivery was very late", "partial"),
    ("I changed my mind", "partial"),
    ("I just felt like it", "deny"),
])
def test_rules_pick_the_right_decision(reason, decision):
    assert nodes.ask_rules(make_state(reason=reason))["decision"] == decision


def test_assess_denies_a_missing_order():
    state = run_intake_and_assess(order_id="9999")
    assert state["decision"] == "deny"
    assert state["amount"] == 0


def test_assess_denies_an_already_refunded_order():
    database.record_payment("earlier-run", "1001", 99.0, "earlier refund")
    state = run_intake_and_assess(order_id="1001")
    assert state["decision"] == "deny"
    assert "already" in state["decision_reason"]


def test_assess_never_lets_the_ai_overpay(monkeypatch):
    # Pretend the AI went wild and suggested ₹99,999 for a ₹99 order.
    monkeypatch.setattr(nodes, "ask_rules",
                        lambda state: {"decision": "approve", "amount": 99999, "reason": "!"})
    state = run_intake_and_assess(order_id="1001", amount=99)
    assert state["amount"] == 99.0


@pytest.mark.parametrize("mode, gemini_key, claude_key, expected", [
    ("auto", "g", "", "gemini"),
    ("auto", "", "c", "claude"),
    ("auto", "g", "c", "gemini"),
    ("auto", "", "", "rules"),
    ("rules", "g", "c", "rules"),
    ("claude", "g", "c", "claude"),
])
def test_choosing_the_ai(mode, gemini_key, claude_key, expected):
    assert config.choose_ai(mode, gemini_key, claude_key) == expected


class FakeGemini:
    """Stands in for Google's client, so the tests never call the real AI."""
    answer = '{"decision": "approve", "amount": 99999, "reason": "Arrived broken."}'
    sent = {}

    def __init__(self, api_key):
        self.interactions = self

    def create(self, **request):
        FakeGemini.sent = request
        return SimpleNamespace(output_text=self.answer)


def test_gemini_drafts_the_decision_and_is_still_clamped(monkeypatch):
    monkeypatch.setattr(config, "AI_PROVIDER", "gemini")
    monkeypatch.setattr(nodes.genai, "Client", FakeGemini)
    state = run_intake_and_assess(order_id="1001", reason="It arrived broken")
    assert state["ai_source"] == "gemini"
    assert state["amount"] == 99.0                          # not the 99,999 it asked for
    assert "It arrived broken" in FakeGemini.sent["input"]
    assert FakeGemini.sent["store"] is False
    assert database.list_audit()[0]["actor"] == "agent (gemini)"


@pytest.mark.parametrize("provider", ["gemini", "claude"])
def test_assess_falls_back_to_rules_when_the_ai_fails(monkeypatch, provider):
    def broken(state):
        raise RuntimeError("no internet")

    monkeypatch.setattr(config, "AI_PROVIDER", provider)
    monkeypatch.setattr(nodes, f"ask_{provider}", broken)
    state = run_intake_and_assess(reason="It arrived broken")
    assert state["ai_source"] == "rules"
    assert state["decision"] == "approve"
    entry = database.list_audit()[0]
    assert entry["actor"] == "agent (rules)" and "didn't answer" in entry["details"]


@pytest.mark.parametrize("code, words", [(429, "limit"), (403, "refused"), (404, "not found"), (503, "busy")])
def test_the_failure_reason_is_short_and_hides_the_full_error(code, words):
    err = RuntimeError("full error text with private details")
    err.status_code = code
    assert words in nodes.explain_failure(err)
    assert "private" not in nodes.explain_failure(err)


def test_assess_writes_a_drafted_audit_entry():
    run_intake_and_assess()
    assert [a["action"] for a in database.list_audit()] == ["drafted"]


# ---------- notify ----------

def test_notify_writes_a_refund_message():
    state = run_intake_and_assess()
    state.update(final_amount=99.0, final_reason="Sorry about that.")
    result = nodes.notify(state)
    assert result["status"] == "completed"
    assert "₹99" in result["customer_message"]
    assert result["customer_message"].startswith("Hi Asha")


def test_notify_writes_a_no_refund_message():
    state = run_intake_and_assess()
    state.update(final_amount=0.0, final_reason="Item was worn.")
    result = nodes.notify(state)
    assert result["status"] == "rejected"
    assert "unable to offer a refund" in result["customer_message"]
