// RunsTable.jsx - every refund the agent has handled, with the customer message.
import { useState } from "react";
import { money, when } from "../api.js";
import RefreshButton from "./RefreshButton.jsx";

export const STATUS_TEXT = {
  pending_review: "Waiting for review",
  completed: "Refunded",
  rejected: "No refund",
  failed: "Failed",
  running: "Running",
};

export default function RunsTable({ runs, onRefresh, updatedAt }) {
  const [openId, setOpenId] = useState(null); // which row shows its customer message

  return (
    <>
      <div className="page-head with-action">
        <div>
          <h1>All refunds</h1>
          <p>Every request the agent has handled, newest first. Select a row to read the message drafted for the customer.</p>
        </div>
        <RefreshButton onRefresh={onRefresh} updatedAt={updatedAt} />
      </div>
      <section className="panel flush">
        <div className="table-wrap" tabIndex={0} role="region" aria-label="All refunds table">
          <table>
            <thead>
              <tr><th>Requested</th><th>Order</th><th className="num">Asked</th><th>Agent suggested</th><th className="num">Refunded</th><th>Status</th></tr>
            </thead>
            <tbody>
              {runs.length === 0 && <tr><td colSpan="6" className="muted">No refunds yet. <a href="#/new">Send a test request</a></td></tr>}
              {runs.map((r) => (
                <RunRow key={r.run_id} run={r} open={openId === r.run_id}
                        onToggle={() => setOpenId(openId === r.run_id ? null : r.run_id)} />
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function RunRow({ run, open, onToggle }) {
  return (
    <>
      <tr className="clickable" onClick={onToggle} tabIndex={0} aria-expanded={open}
          onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && (e.preventDefault(), onToggle())}>
        <td>{when(run.created_at)}</td>
        <td><strong>{run.product ?? "Unknown"}</strong><div className="muted">Order {run.order_id}</div></td>
        <td className="num">{money(run.requested_amount)}</td>
        <td>{run.draft_decision ?? "–"} {run.draft_amount != null && <span className="muted">{money(run.draft_amount)}</span>}</td>
        <td className="num strong">{money(run.final_amount)}</td>
        <td><span className={"status " + run.status}>{STATUS_TEXT[run.status] ?? run.status}</span></td>
      </tr>
      {open && (
        <tr className="detail">
          <td colSpan="6">
            <p><strong>Customer wrote:</strong> {run.customer_reason}</p>
            {run.customer_message
              ? <pre className="message">{run.customer_message}</pre>
              : <p className="muted">The customer message is written after a reviewer decides.</p>}
            <p className="muted small">Run <code>{run.run_id}</code></p>
          </td>
        </tr>
      )}
    </>
  );
}
