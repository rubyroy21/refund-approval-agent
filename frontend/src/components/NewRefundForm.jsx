// NewRefundForm.jsx - start a refund as if you were a customer (calls POST /refunds).
import { useState } from "react";
import { api, money } from "../api.js";

// One-click examples for the demo (amounts in rupees).
const EXAMPLES = [
  { label: "Broken phone cover, ₹99", order: "1001", reason: "The phone cover arrived broken", amount: 99 },
  { label: "Jacket no longer wanted, ₹2,999", order: "1002", reason: "I changed my mind about the jacket", amount: 2999 },
  { label: "Defective laptop, ₹54,990", order: "1004", reason: "The laptop screen is defective", amount: 54990 },
];

export default function NewRefundForm({ orders, threshold, onDone }) {
  const [orderId, setOrderId] = useState("");
  const [reason, setReason] = useState("");
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null); // {type: "ok" | "error", text, toQueue}

  function chooseOrder(id) {
    setOrderId(id);
    const order = orders.find((o) => o.order_id === id);
    if (order) setAmount(String(order.amount_paid)); // suggest the full price
  }

  function fillExample(ex) {
    setOrderId(ex.order); setReason(ex.reason); setAmount(String(ex.amount)); setResult(null);
  }

  async function submit(event) {
    event.preventDefault(); // stop the browser reloading the page
    setBusy(true); setResult(null);
    try {
      const run = await api.createRefund(orderId, reason, Number(amount));
      if (run.status === "pending_review") {
        setResult({ type: "warn", toQueue: true,
          text: `Above ${money(threshold)}, so it's waiting in the review queue. The agent suggests ${money(run.draft_amount)}. `
              + "Because you entered it, another reviewer must decide it." });
      } else if (run.status === "completed") {
        setResult({ type: "ok", text: `Refunded ${money(run.final_amount)} automatically. No review needed.` });
      } else {
        setResult({ type: "error", text: `No refund: ${run.draft_reason}` });
      }
      setReason(""); setAmount(""); setOrderId("");
      onDone();
    } catch (err) {
      setResult({ type: "error", text: err.message });
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <div className="page-head">
        <h1>New request</h1>
        <p>Enter a refund for a customer (for example after a phone call). The agent decides, and anything above {money(threshold)} goes to the review queue for another reviewer.</p>
      </div>

      <section className="panel">
        <div className="examples">
          <span className="muted">Fill in an example:</span>
          {EXAMPLES.map((ex) => (
            <button type="button" className="chip" key={ex.label} onClick={() => fillExample(ex)}>{ex.label}</button>
          ))}
        </div>

        <form className="form" onSubmit={submit}>
          <label>Order
            <select value={orderId} onChange={(e) => chooseOrder(e.target.value)} required>
              <option value="">Choose an order</option>
              {orders.map((o) => (
                <option key={o.order_id} value={o.order_id}>
                  {o.order_id}: {o.product} ({money(o.amount_paid)})
                </option>
              ))}
            </select>
          </label>
          <label>Amount (₹)
            <input type="number" min="0.01" step="0.01" value={amount}
                   onChange={(e) => setAmount(e.target.value)} required />
          </label>
          <label className="wide">Reason
            <input value={reason} onChange={(e) => setReason(e.target.value)}
                   placeholder="For example: the item arrived damaged" maxLength={1000} required />
          </label>
          <div className="wide">
            <button className="btn primary" disabled={busy}>{busy ? "Agent is deciding…" : "Send to agent"}</button>
          </div>
        </form>

        {result && (
          <div className={"banner " + result.type} role="status">
            {result.text} {result.toQueue && <a href="#/queue">Open the review queue</a>}
          </div>
        )}
      </section>
    </>
  );
}
