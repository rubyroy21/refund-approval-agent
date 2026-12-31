// CustomerPage.jsx - the customer's side: ask for a refund, or check one.
// No sign-in needed. Customers only see the result, never the agent's notes.
import { useEffect, useRef, useState } from "react";
import { api, money, when } from "../api.js";
import Icon from "./Icon.jsx";
import { EXAMPLES } from "../examples.js";

// What each status means, in words a customer understands.
const CUSTOMER_STATUS = {
  pending_review: "Being reviewed by our team",
  completed: "Refund approved",
  rejected: "Not refunded",
  failed: "Something went wrong",
  running: "Being processed",
};

export default function CustomerPage({ config }) {
  const threshold = config?.threshold ?? 100;
  const [orderId, setOrderId] = useState("");
  const [reason, setReason] = useState("");
  const [amount, setAmount] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);       // the refund just sent
  const [reference, setReference] = useState("");
  const [lookup, setLookup] = useState(null);       // a refund looked up by reference
  const [lookupError, setLookupError] = useState("");

  // Scroll down to the answer, so nobody misses it on a small screen.
  const resultBox = useRef(null);
  useEffect(() => {
    if (result) resultBox.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [result]);

  function fillExample(ex) {
    setOrderId(ex.order); setReason(ex.reason); setAmount(String(ex.amount)); setError(""); setResult(null);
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
      {/* Blue band at the top, like the panel on the sign-in page */}
      <div className="customer-hero">
        <div className="customer-hero-text">
          <h1>Ask for a refund</h1>
          <p>Tell us what went wrong. Refunds up to {money(threshold)} are decided straight away, and our team checks the rest.</p>
        </div>
      </div>

      <main className="customer-main">
        <section className="panel request-card">
          <h2>Try an example</h2>
          <div className="example-cards">
            {EXAMPLES.map((ex) => (
              <button type="button" className="example-card" key={ex.label} onClick={() => fillExample(ex)}
                      aria-pressed={orderId === ex.order && reason === ex.reason}>
                <span className="example-icon"><Icon name={ex.icon} size={24} /></span>
                <span className="example-text">
                  <span className="example-title">{ex.title}</span>
                  <strong>{money(ex.amount)}</strong>
                </span>
                {ex.amount > threshold
                  ? <span className="status marigold">Review</span>
                  : <span className="status leaf">Instant</span>}
              </button>
            ))}
          </div>

          <h2 className="form-title">Your request</h2>
          <form className="form" onSubmit={submit}>
            <label>Order number
              <input value={orderId} onChange={(e) => setOrderId(e.target.value)}
                     placeholder="For example 1004" required maxLength={20} />
            </label>
            <label>Amount (₹)
              <input type="number" min="0.01" step="0.01" value={amount} placeholder="For example 2999"
                     onChange={(e) => setAmount(e.target.value)} required />
            </label>
            <label className="wide">Why do you want a refund?
              <textarea rows={3} value={reason} onChange={(e) => setReason(e.target.value)}
                        placeholder="For example: the item arrived damaged" maxLength={1000} required />
            </label>
            <div className="wide">
              <button className="btn primary big request-button" disabled={busy}>
                {busy ? "Sending…" : "Send refund request"}
              </button>
            </div>
          </form>

          {error && <div className="banner error" role="alert">{error}</div>}
          {result && <div className="result-box" ref={resultBox}><RefundResult refund={result} /></div>}
        </section>

        <div className="customer-side">
          <section className="panel">
            <h2>What happens next</h2>
            <ol className="next-steps">
              <li><span className="kpi-icon blue"><Icon name="search" size={20} /></span>
                <div><strong>We check your order</strong><p>Our assistant reads your reason and drafts a decision.</p></div></li>
              <li><span className="kpi-icon amber"><Icon name="user" size={20} /></span>
                <div><strong>A person checks large refunds</strong><p>Anything above {money(threshold)} waits for our team.</p></div></li>
              <li><span className="kpi-icon green"><Icon name="check" size={20} /></span>
                <div><strong>You get an answer</strong><p>Use your reference below to see the result.</p></div></li>
            </ol>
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
        </div>
      </main>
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
