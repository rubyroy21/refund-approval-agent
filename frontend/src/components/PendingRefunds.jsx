// PendingRefunds.jsx - refunds waiting for a human, with Approve / Edit / Reject.
// Each button calls POST /refunds/{id}/decision, which resumes the paused graph.
// The server records the signed-in reviewer as the person who decided.
import { useState } from "react";
import { api, money, when } from "../api.js";
import Icon from "./Icon.jsx";

const SUGGESTION = { approve: "a full refund", partial: "a partial refund", deny: "no refund" };

// The confirmation shown at the top of the queue after a decision.
function resultText(action, product, finalAmount) {
  if (action === "reject") return `Rejected the refund for ${product}.`;
  if (!finalAmount) return `Decided: no refund for ${product}.`;
  const verb = action === "edit" ? "Edited and approved" : "Approved";
  return `${verb}: ${money(finalAmount)} for ${product}.`;
}

export default function PendingRefunds({ pending, username, onDecided }) {
  if (pending.length === 0) {
    return (
      <div className="empty">
        <span className="empty-icon"><Icon name="check" size={26} /></span>
        <p className="empty-title">The queue is clear</p>
        <p className="empty-text">Nothing is waiting for a decision. Refunds above the threshold will show up here.</p>
        <a className="btn" href="#/new"><Icon name="plus" size={18} /> Send a test request</a>
      </div>
    );
  }
  return (
    <div className="queue">
      {pending.map((r) => <ReviewCard key={r.run_id} refund={r} username={username} onDecided={onDecided} />)}
    </div>
  );
}

function ReviewCard({ refund, username, onDecided }) {
  // mode: "view" (three buttons) | "edit" (change amount/reason) | "reject" (give a reason)
  const [mode, setMode] = useState("view");
  const [amount, setAmount] = useState(String(refund.draft_amount ?? ""));
  const [reason, setReason] = useState(refund.draft_reason ?? "");
  const [rejectReason, setRejectReason] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const tooMuch = amount !== "" && Number(amount) > refund.amount_paid;
  // The "four eyes" rule: if you typed this request in, someone else must decide it.
  const enteredByMe = refund.requested_by === username;

  async function send(decision) {
    setBusy(true); setError("");
    try {
      const done = await api.decide(refund.run_id, decision);
      onDecided(resultText(decision.action, refund.product, done.final_amount));
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <article className="review-card">
      {/* Top part: who, what, why, and the two amounts */}
      <div className="review-body">
        <header className="review-head">
          <div>
            <h2>{refund.product ?? "Unknown product"}</h2>
            <p className="muted">
              {refund.customer_name}, paid {money(refund.amount_paid)}. Requested {when(refund.created_at)}.
            </p>
          </div>
          <div className="review-tags">
            <span className="status pending_review">Needs review</span>
            <span className="order-no">Order {refund.order_id}</span>
          </div>
        </header>

        <div className="reason">
          <span className="reason-label">Customer's reason</span>
          <p>{refund.customer_reason}</p>
        </div>

        <div className="ledger">
          <div className="ledger-col">
            <span className="ledger-label">Customer asked for</span>
            <span className="amount">{money(refund.requested_amount)}</span>
          </div>
          <div className={"ledger-col suggests " + refund.draft_decision}>
            <span className="ledger-label">Agent suggests {SUGGESTION[refund.draft_decision] ?? refund.draft_decision}</span>
            <span className="amount">{money(refund.draft_amount)}</span>
            <span className="muted">{refund.draft_reason}</span>
          </div>
        </div>
      </div>

      {/* Bottom strip: the reviewer's buttons (or the edit / reject form) */}
      <div className="review-foot">
        {enteredByMe && (
          <p className="muted small">You entered this request, so another reviewer must decide it.</p>
        )}
        {mode === "view" && !enteredByMe && (
          <div className="actions">
            <button className="btn approve" disabled={busy} onClick={() => send({ action: "approve" })}>
              {refund.draft_amount > 0 ? `Approve ${money(refund.draft_amount)}` : "Approve no refund"}
            </button>
            <button className="btn" disabled={busy} onClick={() => setMode("edit")}>Edit amount or reason</button>
            <button className="btn reject" disabled={busy} onClick={() => setMode("reject")}>Reject</button>
          </div>
        )}

        {mode === "edit" && (
          <div className="inline-form">
            <label>New amount (₹)
              <input type="number" min="0" step="0.01" max={refund.amount_paid} autoFocus
                     value={amount} onChange={(e) => setAmount(e.target.value)}
                     aria-invalid={tooMuch} />
              {tooMuch && <span className="field-error">Can't be more than the {money(refund.amount_paid)} the customer paid.</span>}
            </label>
            <label className="wide">Reason the customer will see
              <input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={1000} />
            </label>
            <div className="actions">
              <button className="btn approve" disabled={busy || amount === "" || tooMuch}
                      onClick={() => send({ action: "edit", amount: Number(amount), reason })}>
                Pay {amount === "" ? "" : money(amount)}
              </button>
              <button className="btn" disabled={busy} onClick={() => setMode("view")}>Cancel</button>
            </div>
          </div>
        )}

        {mode === "reject" && (
          <div className="inline-form">
            <label className="wide">Reason the customer will see (optional)
              <input value={rejectReason} onChange={(e) => setRejectReason(e.target.value)}
                     autoFocus maxLength={1000} />
            </label>
            <div className="actions">
              <button className="btn reject solid" disabled={busy}
                      onClick={() => send({ action: "reject", reason: rejectReason || null })}>Reject refund</button>
              <button className="btn" disabled={busy} onClick={() => setMode("view")}>Cancel</button>
            </div>
          </div>
        )}

        {error && <div className="banner error" role="alert">{error}</div>}
      </div>
    </article>
  );
}
