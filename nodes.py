"""
nodes.py - the five steps ("nodes") of the refund agent.

Think of the agent as an assembly line. A "state" box travels down the
line, and each step reads it and adds something:

    intake  ->  assess  ->  gate  ->  execute  ->  notify

Every node is a normal Python function:
    it receives the state  ->  it returns ONLY the fields it changed.
LangGraph (Step 4) merges those changes back into the state for us.
"""
import json
from typing import Optional, TypedDict

import anthropic
from google import genai
from langgraph.types import interrupt

import config
import database
from money import format_inr


# ---------------------------------------------------------------------------
# The STATE: everything we know about one refund request.
# total=False means a field can be missing until a step fills it in.
# ---------------------------------------------------------------------------
class RefundState(TypedDict, total=False):
    # Filled in when the run starts
    run_id: str
    order_id: str
    customer_reason: str
    requested_amount: float

    # intake
    order: Optional[dict]
    refundable_amount: float      # paid minus anything already refunded
    error: Optional[str]

    # assess (the AI's draft)
    decision: str                 # "approve" | "partial" | "deny"
    amount: float
    decision_reason: str
    ai_source: str                # "gemini", "claude" or "rules"

    # gate (the final say)
    needs_review: bool
    review_action: Optional[str]  # "approve" | "edit" | "reject" (humans only)
    decided_by: str               # "system" or the reviewer's name
    final_amount: float
    final_reason: str

    # execute + notify
    payment_id: Optional[int]
    customer_message: str
    status: str                   # "completed" or "rejected"


# ===========================================================================
# 1. INTAKE - read the request and look up the order
# ===========================================================================
def intake(state: RefundState) -> dict:
    order = database.get_order(state["order_id"])

    if order is None:
        return {"order": None, "refundable_amount": 0.0,
                "error": f"Order {state['order_id']} was not found."}

    # How much can still be refunded? (stops refunding the same money twice)
    refundable = round(order["amount_paid"] - database.total_refunded(order["order_id"]), 2)
    return {"order": order, "refundable_amount": refundable, "error": None}


# ===========================================================================
# 2. ASSESS - the AI drafts a decision, an amount and a short reason
# ===========================================================================
REFUND_POLICY = """You review refund requests for an online store in India.
All amounts are in Indian rupees (INR); answer with the amount in rupees.
Store policy:
- Damaged, defective, wrong or missing items: approve a full refund.
- Late delivery: partial refund (about 20-50% of the price) is usual.
- Changed mind / no longer wanted: partial refund (about 50%), unless clearly unreasonable.
- Never refund more than the refundable amount you are given.
- Deny if the reason is not a valid refund reason or nothing is refundable.
Keep the reason short (one sentence) and polite; it may be shown to a staff reviewer."""

# The exact JSON shape we want back from the AI.
DECISION_SCHEMA = {
    "type": "object",
    "properties": {
        "decision": {"type": "string", "enum": ["approve", "partial", "deny"]},
        "amount": {"type": "number"},
        "reason": {"type": "string"},
    },
    "required": ["decision", "amount", "reason"],
    "additionalProperties": False,
}


def describe_request(state: RefundState) -> str:
    """The refund request written out as text for the AI to read."""
    order = state["order"]
    return (
        f"Order {order['order_id']}: {order['product']}, paid {format_inr(order['amount_paid'])} "
        f"on {order['order_date']}.\n"
        f"Refundable amount left: {format_inr(state['refundable_amount'])}\n"
        f"Customer asks for: {format_inr(state['requested_amount'])}\n"
        f"Customer's reason: {state['customer_reason']}"
    )


def ask_gemini(state: RefundState) -> dict:
    """Ask Google Gemini for a decision. Returns {"decision", "amount", "reason"}."""
    client = genai.Client(api_key=config.GEMINI_API_KEY)
    interaction = client.interactions.create(
        model=config.GEMINI_MODEL,
        system_instruction=REFUND_POLICY,
        input=describe_request(state),
        # Make Gemini answer in exactly our JSON shape:
        response_format={"type": "text", "mime_type": "application/json", "schema": DECISION_SCHEMA},
        generation_config={"thinking_level": "low"},   # a short decision, so keep it quick
        store=False,                                   # don't keep customer requests at Google
        timeout=30,                                    # seconds; after that the rules take over
    )
    return json.loads(interaction.output_text)


def ask_claude(state: RefundState) -> dict:
    """Ask Claude for a decision. Returns {"decision", "amount", "reason"}."""
    client = anthropic.Anthropic()  # reads ANTHROPIC_API_KEY from the environment
    response = client.beta.messages.create(
        model=config.CLAUDE_MODEL,
        max_tokens=2000,
        system=REFUND_POLICY,
        messages=[{"role": "user", "content": describe_request(state)}],
        # Make Claude answer in exactly our JSON shape:
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": DECISION_SCHEMA}},
        # If the model declines, Anthropic retries on a recommended fallback model:
        betas=["server-side-fallback-2026-07-01"],
        fallbacks="default",
    )

    if response.stop_reason == "refusal":
        raise RuntimeError("The model declined to answer.")

    text = next(block.text for block in response.content if block.type == "text")
    return json.loads(text)


def ask_rules(state: RefundState) -> dict:
    """The offline "fake AI": simple keyword rules that follow the same policy."""
    reason = state["customer_reason"].lower()
    asked = state["requested_amount"]

    if any(word in reason for word in ["damaged", "broken", "defective", "wrong item",
                                       "missing", "never arrived", "not delivered"]):
        return {"decision": "approve", "amount": asked,
                "reason": "Item was damaged, wrong or missing, so a full refund is fair."}
    if "late" in reason or "delay" in reason:
        return {"decision": "partial", "amount": round(asked * 0.3, 2),
                "reason": "Delivery was late; offering 30% back as goodwill."}
    if any(word in reason for word in ["changed my mind", "don't want", "do not want",
                                       "don't like", "too small", "too big", "size"]):
        return {"decision": "partial", "amount": round(asked * 0.5, 2),
                "reason": "Customer no longer wants the item; 50% refund per policy."}
    return {"decision": "deny", "amount": 0.0,
            "reason": "The reason given is not covered by our refund policy."}


def explain_failure(err: Exception) -> str:
    """Why the AI didn't answer, in a few plain words for the audit log.
    We never copy the full error there; it goes to the server log only."""
    code = getattr(err, "status_code", None)
    if code == 429:
        return "usage limit reached (429)"
    if code in (400, 401, 403):
        return f"key or request refused ({code})"
    if code == 404:
        return "model not found (404)"
    if code and code >= 500:
        return f"service busy ({code})"
    if "Timeout" in type(err).__name__:
        return "took too long"
    return type(err).__name__


def assess(state: RefundState) -> dict:
    note = ""       # added to the audit log when the AI could not be used
    # Problems found at intake mean an automatic "deny" - no AI needed.
    if state.get("error"):
        draft = {"decision": "deny", "amount": 0.0, "reason": state["error"]}
        source = "rules"
    elif state["refundable_amount"] <= 0:
        draft = {"decision": "deny", "amount": 0.0,
                 "reason": "This order has already been fully refunded."}
        source = "rules"
    elif config.AI_PROVIDER != "rules":
        source = config.AI_PROVIDER
        try:
            draft = ask_gemini(state) if source == "gemini" else ask_claude(state)
        except Exception as err:  # no internet, bad key, refusal... keep the demo running
            print(f"[assess] {source} unavailable ({err}); using offline rules instead.")
            draft = ask_rules(state)
            note = f" [{source.capitalize()} didn't answer: {explain_failure(err)}. Rules used instead.]"
            source = "rules"
    else:
        draft = ask_rules(state)
        source = "rules"

    # Safety net: never trust the AI blindly. Keep the amount between 0 and what is refundable.
    amount = max(0.0, min(float(draft["amount"]), state.get("refundable_amount", 0.0)))
    if draft["decision"] == "deny":
        amount = 0.0

    database.add_audit(state["run_id"], actor=f"agent ({source})", action="drafted",
                       amount=amount, details=f"{draft['decision']}: {draft['reason']}{note}")

    return {"decision": draft["decision"], "amount": round(amount, 2),
            "decision_reason": draft["reason"], "ai_source": source}


# ===========================================================================
# 3. GATE - big refunds pause and wait for a human
# ===========================================================================
def gate(state: RefundState) -> dict:
    # We check the BIGGER of "what the customer asked for" and "what the AI drafted".
    # That way the AI cannot skip human review by simply denying a large refund.
    amount_at_stake = max(state["amount"], state["requested_amount"])

    if amount_at_stake <= config.REFUND_THRESHOLD:
        # Small refund: no human needed.
        database.add_audit(state["run_id"], actor="system", action="auto_" + state["decision"],
                           amount=state["amount"],
                           details=f"At or below the {format_inr(config.REFUND_THRESHOLD)} threshold")
        return {"needs_review": False, "review_action": None, "decided_by": "system",
                "final_amount": state["amount"], "final_reason": state["decision_reason"]}

    # Big refund: PAUSE here. interrupt() saves the state and stops the run.
    # The run continues later when a reviewer sends their decision (Step 5).
    # Note: when the run resumes, LangGraph runs this function again from the top,
    # and this time interrupt() returns the reviewer's answer instead of pausing.
    # That is why there are no database writes above this line on this path.
    human = interrupt({
        "message": "Refund above threshold - please review",
        "draft_decision": state["decision"],
        "draft_amount": state["amount"],
        "draft_reason": state["decision_reason"],
    })

    action = human["action"]                      # "approve" | "edit" | "reject"
    reviewer = human.get("reviewer") or "reviewer"

    if action == "approve":
        final_amount, final_reason = state["amount"], state["decision_reason"]
    elif action == "edit":
        # Reviewers may change the amount and/or reason, but never above what is refundable.
        new_amount = float(human.get("amount", state["amount"]))
        final_amount = round(max(0.0, min(new_amount, state["refundable_amount"])), 2)
        final_reason = human.get("reason") or state["decision_reason"]
    else:  # reject
        final_amount = 0.0
        final_reason = human.get("reason") or "Refund rejected by reviewer."

    past_tense = {"approve": "approved", "edit": "edited", "reject": "rejected"}
    database.add_audit(state["run_id"], actor=reviewer, action=past_tense[action],
                       amount=final_amount, details=final_reason)

    return {"needs_review": True, "review_action": action, "decided_by": reviewer,
            "final_amount": final_amount, "final_reason": final_reason}


def route_after_gate(state: RefundState) -> str:
    """Decide where to go after the gate: pay the money, or skip straight to notify."""
    if state["final_amount"] > 0:
        return "execute"
    return "notify"


# ===========================================================================
# 4. EXECUTE - record the refund in the payments table
# ===========================================================================
def execute(state: RefundState) -> dict:
    payment_id = database.record_payment(state["run_id"], state["order_id"],
                                         state["final_amount"], state["final_reason"])
    database.add_audit(state["run_id"], actor="system", action="paid",
                       amount=state["final_amount"], details=f"Payment #{payment_id}")
    return {"payment_id": payment_id}


# ===========================================================================
# 5. NOTIFY - draft the message to the customer
# ===========================================================================
def notify(state: RefundState) -> dict:
    order = state.get("order") or {}
    name = order.get("customer_name", "there").split()[0]
    product = order.get("product", "your order")
    amount = state.get("final_amount", 0.0)

    if amount > 0:
        message = (f"Hi {name},\n\nGood news: we have refunded {format_inr(amount)} for your {product} "
                   f"(order {state['order_id']}). {state['final_reason']}\n"
                   f"The money should reach you within 5-7 business days.\n\nThank you,\nCustomer Care")
        status = "completed"
    else:
        message = (f"Hi {name},\n\nThank you for contacting us about order {state['order_id']}. "
                   f"We are unable to offer a refund this time. {state.get('final_reason', '')}\n"
                   f"If you have more details, just reply to this message.\n\nThank you,\nCustomer Care")
        status = "rejected"

    return {"customer_message": message, "status": status}
