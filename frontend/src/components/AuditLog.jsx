// AuditLog.jsx - who decided what, and when (for Finance).
import { useState } from "react";
import { money, when } from "../api.js";
import RefreshButton from "./RefreshButton.jsx";

// Plain-language names for the actions stored in the database.
const ACTION_TEXT = {
  requested: "Requested",
  drafted: "Drafted decision",
  sent_for_review: "Sent for review",
  auto_approve: "Approved automatically",
  auto_partial: "Part-refunded automatically",
  auto_deny: "Declined automatically",
  approved: "Approved",
  edited: "Edited and approved",
  rejected: "Rejected",
  paid: "Paid",
  failed: "Failed",
};

const TONE = {
  paid: "leaf", approved: "leaf", auto_approve: "leaf", auto_partial: "leaf", edited: "leaf",
  sent_for_review: "marigold", rejected: "refuse", auto_deny: "refuse", failed: "refuse",
};

// The actions only a person can do.
const HUMAN_DECISIONS = ["approved", "edited", "rejected"];

export default function AuditLog({ entries, runs, onRefresh, updatedAt }) {
  const [onlyDecisions, setOnlyDecisions] = useState(false);
  const shown = onlyDecisions ? entries.filter((a) => HUMAN_DECISIONS.includes(a.action)) : entries;

  // Look up the product and order for each run, so the log is easy to read.
  const runById = Object.fromEntries(runs.map((r) => [r.run_id, r]));

  return (
    <>
      <div className="page-head with-action">
        <div>
          <h1>Audit log</h1>
          <p>Who decided what, and when. Newest first.</p>
        </div>
        <RefreshButton onRefresh={onRefresh} updatedAt={updatedAt} />
      </div>
      <div className="segmented" role="group" aria-label="Which entries to show">
        <button aria-pressed={!onlyDecisions} onClick={() => setOnlyDecisions(false)}>All steps</button>
        <button aria-pressed={onlyDecisions} onClick={() => setOnlyDecisions(true)}>Reviewer decisions</button>
      </div>
      <section className="panel flush">
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Audit log table">
          <table>
            <thead>
              <tr><th>When</th><th>Who</th><th>What happened</th><th className="num">Amount</th><th>Details</th><th>Refund</th></tr>
            </thead>
            <tbody>
              {shown.length === 0 && <tr><td colSpan="6" className="muted">Nothing recorded yet.</td></tr>}
              {shown.map((a) => (
                <tr key={a.id}>
                  <td>{when(a.created_at)}</td>
                  <td><strong>{a.actor}</strong></td>
                  <td><span className={"status " + (TONE[a.action] ?? "")}>{ACTION_TEXT[a.action] ?? a.action}</span></td>
                  <td className="num">{money(a.amount)}</td>
                  <td className="wrap muted">{a.details}</td>
                  <td>
                    {runById[a.run_id]?.product ?? "Unknown product"}
                    <div className="muted">Order {runById[a.run_id]?.order_id ?? "–"}, run <code>{a.run_id}</code></div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
