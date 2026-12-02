// CustomerPage.jsx - the customer's side: ask for a refund, or check one.
// No sign-in needed. Customers only see the result, never the agent's notes.
import { useState } from "react";
import { api, money, when } from "../api.js";
import Icon from "./Icon.jsx";

// What each status means, in words a customer understands.
const CUSTOMER_STATUS = {
  pending_review: "Being reviewed by our team",
  completed: "Refund approved",
  rejected: "Not refunded",
  failed: "Something went wrong",
  running: "Being processed",
};

// One-click examples for the demo (amounts in rupees).
const EXAMPLES = [
  { label: "Broken phone cover, ₹99", order: "1001", reason: "The phone cover arrived broken", amount: 99 },
  { label: "Jacket no longer wanted, ₹2,999", order: "1002", reason: "I changed my mind about the jacket", amount: 2999 },
  { label: "Defective laptop, ₹54,990", order: "1004", reason: "The laptop screen is defective", amount: 54990 },
];

export default function CustomerPage({ config }) {
  const [orderId, setOrderId] = useState("");
  const [reason, setReason] = useState("");
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);       // the refund just sent
  const [reference, setReference] = useState("");
  const [lookup, setLookup] = useState(null);       // a refund looked up by reference
  const [lookupError, setLookupError] = useState("");

  function fillExample(ex) {
    setOrderId(ex.order); setReason(ex.reason); setAmount(String(ex.amount)); setError("");
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true); setError(""); setResult(null);
    try {
      setResult(await api.createRefund(orderId.trim(), reason, Number(amount)));
      setOrderId(""); setReason(""); setAmount("");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function check(event) {
    event.preventDefault();
    setLookupError(""); setLookup(null);
    try {
      setLookup(await api.refundStatus(reference));
    } catch (err) {
      setLookupError(err.message);
    }
  }

  return (
    <>
      <section className="panel">
        <h1 className="public-title">Ask for a refund</h1>
        <p className="muted">
          Small refunds are approved straight away. Refunds above {money(config?.threshold ?? 100)} are checked by our team first.
        </p>

        <div className="examples">
          <span className="muted">Try an example:</span>
          {EXAMPLES.map((ex) => (
            <button type="button" className="chip" key={ex.label} onClick={() => fillExample(ex)}>{ex.label}</button>
          ))}
        </div>

        <form className="form" onSubmit={submit}>
          <label>Order number
            <input value={orderId} onChange={(e) => setOrderId(e.target.value)}
                   placeholder="For example 1004" required maxLength={20} />
          </label>
          <label>Amount (₹)
            <input type="number" min="0.01" step="0.01" value={amount}
                   onChange={(e) => setAmount(e.target.value)} required />
          </label>
          <label className="wide">Why do you want a refund?
            <input value={reason} onChange={(e) => setReason(e.target.value)}
                   placeholder="For example: the item arrived damaged" maxLength={1000} required />
          </label>
          <div className="wide">
            <button className="btn primary" disabled={busy}>{busy ? "Sending…" : "Send refund request"}</button>
          </div>
        </form>

        {error && <div className="banner error" role="alert">{error}</div>}
        {result && <RefundResult refund={result} />}
      </section>

      <section className="panel">
        <h2>Check a refund</h2>
        <p className="muted">Type the reference you got when you sent your request.</p>
        <form className="inline-search" onSubmit={check}>
          <input value={reference} onChange={(e) => setReference(e.target.value)}
                 placeholder="For example 3f9a1c0b7e" required maxLength={40} aria-label="Reference" />
          <button className="btn"><Icon name="search" size={18} /> Check status</button>
        </form>
        {lookupError && <div className="banner error" role="alert">{lookupError}</div>}
        {lookup && <RefundResult refund={lookup} />}
      </section>
    </>
  );
}

function RefundResult({ refund }) {
  const tone = refund.status === "completed" ? "ok" : refund.status === "pending_review" ? "warn" : "error";
  return (
    <div className={"banner " + tone} role="status">
      <p><strong>{CUSTOMER_STATUS[refund.status] ?? refund.status}</strong>
        {refund.status === "completed" && <>: {money(refund.final_amount)}</>}</p>
      {refund.customer_message && <p className="customer-message">{refund.customer_message}</p>}
      {refund.status === "pending_review" && <p>We'll decide soon. Check back with your reference.</p>}
      <p className="small">Your reference: <code>{refund.run_id}</code> (sent {when(refund.created_at)})</p>
    </div>
  );
}
