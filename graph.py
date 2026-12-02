"""
graph.py - connects the five steps into one LangGraph "graph".

            START
              |
           intake
              |
           assess
              |
            gate   <-- may PAUSE here and wait for a human
           /    \\
   (money > 0)  (no money)
        |          |
     execute       |
         \\        /
          notify
            |
           END

Two helper functions are all the rest of the app needs:
    start_refund(...)     - starts a new run
    submit_decision(...)  - a human's answer resumes a paused run
"""
import sqlite3
import threading
import uuid

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

import config
import database
from money import format_inr
from nodes import RefundState, assess, execute, gate, intake, notify, route_after_gate


def build_graph():
    builder = StateGraph(RefundState)

    # 1. Add the five steps (nodes)
    builder.add_node("intake", intake)
    builder.add_node("assess", assess)
    builder.add_node("gate", gate)
    builder.add_node("execute", execute)
    builder.add_node("notify", notify)

    # 2. Connect them with arrows (edges)
    builder.add_edge(START, "intake")
    builder.add_edge("intake", "assess")
    builder.add_edge("assess", "gate")
    # After the gate we choose a path: pay first, or go straight to notify.
    builder.add_conditional_edges("gate", route_after_gate,
                                  {"execute": "execute", "notify": "notify"})
    builder.add_edge("execute", "notify")
    builder.add_edge("notify", END)

    # 3. The checkpointer saves the state after every step in checkpoints.db.
    #    This is what lets a paused run wait for hours, even across restarts.
    conn = sqlite3.connect(config.CHECKPOINT_PATH, check_same_thread=False)
    return builder.compile(checkpointer=SqliteSaver(conn))


refund_graph = build_graph()

# Only one run moves at a time. Simple, and it stops two reviewers
# from deciding the same refund at the same moment.
_lock = threading.Lock()


def _thread(run_id):
    """LangGraph keeps each run in its own "thread", found by this id."""
    return {"configurable": {"thread_id": run_id}}


def _save_outcome(run_id):
    """After the graph stops (paused or finished), copy the result into refund_requests."""
    snapshot = refund_graph.get_state(_thread(run_id))
    values = snapshot.values
    draft = {"draft_decision": values.get("decision"),
             "draft_amount": values.get("amount"),
             "draft_reason": values.get("decision_reason")}

    if snapshot.next:  # there is a "next" step, so the run is paused at the gate
        database.update_request(run_id, status="pending_review", **draft)
        database.add_audit(run_id, actor="system", action="sent_for_review",
                           amount=values.get("amount"),
                           details=f"Above the {format_inr(config.REFUND_THRESHOLD)} threshold")
    else:              # the run reached END
        database.update_request(run_id, status=values["status"], **draft,
                                final_amount=values.get("final_amount"),
                                customer_message=values.get("customer_message"))
    return database.get_request(run_id)


def _run_safely(run_id, graph_input):
    """Run the graph; if anything crashes, mark the request as failed (and log it)."""
    try:
        refund_graph.invoke(graph_input, _thread(run_id))
    except Exception as err:
        database.update_request(run_id, status="failed")
        database.add_audit(run_id, actor="system", action="failed", details=str(err))
        raise
    return _save_outcome(run_id)


def start_refund(order_id: str, reason: str, amount: float, requested_by: dict | None = None) -> dict:
    """Start a new refund run. Returns the refund_requests row.

    requested_by is the signed-in reviewer's account when a reviewer types the request
    in for a customer (None when the customer sends it themselves).
    """
    run_id = uuid.uuid4().hex[:10]   # a short random id, e.g. "3f9a1c0b7e"
    database.create_request(run_id, order_id, reason, amount,
                            requested_by=requested_by["username"] if requested_by else None)
    actor = requested_by["name"] if requested_by else "customer"
    database.add_audit(run_id, actor=actor, action="requested", amount=amount, details=reason)

    first_state = {"run_id": run_id, "order_id": order_id,
                   "customer_reason": reason, "requested_amount": amount}
    with _lock:
        return _run_safely(run_id, first_state)


def submit_decision(run_id: str, action: str, reviewer: str,
                    amount: float | None = None, reason: str | None = None,
                    reviewer_username: str | None = None) -> dict:
    """A human's decision on a paused run: action is "approve", "edit" or "reject".

    reviewer is the name written in the audit log. reviewer_username (the signed-in
    account) is used for the "four eyes" rule: you can't decide a refund you asked for.
    """
    if action not in ("approve", "edit", "reject"):
        raise ValueError("action must be approve, edit or reject")
    if action == "edit" and amount is None:
        raise ValueError("an edit needs a new amount")

    with _lock:
        request = database.get_request(run_id)
        if request is None:
            raise LookupError(f"No refund with id {run_id}")
        if request["status"] != "pending_review":
            raise ValueError(f"Refund {run_id} is not waiting for review (status: {request['status']})")
        if reviewer_username and request.get("requested_by") == reviewer_username:
            raise PermissionError("You entered this refund request yourself, so a different reviewer must decide it.")

        # Command(resume=...) wakes the paused gate up. Inside gate(),
        # interrupt() now returns this dictionary.
        answer = {"action": action, "reviewer": reviewer, "amount": amount, "reason": reason}
        return _run_safely(run_id, Command(resume=answer))
