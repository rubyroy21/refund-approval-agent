// AuditLog.jsx - who decided what, and when (for Finance).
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

export default function AuditLog({ entries, onRefresh, updatedAt }) {
  return (
    <>
      <div className="page-head with-action">
        <div>
          <h1>Audit log</h1>
          <p>Every step of every refund, newest first. Finance uses this to see who decided what, and when.</p>
        </div>
        <RefreshButton onRefresh={onRefresh} updatedAt={updatedAt} />
      </div>
      <section className="panel flush">
        <div className="table-wrap">
          <table>
            <thead>
              <tr><th>When</th><th>Who</th><th>What happened</th><th className="num">Amount</th><th>Details</th><th>Run</th></tr>
            </thead>
            <tbody>
              {entries.length === 0 && <tr><td colSpan="6" className="muted">Nothing recorded yet.</td></tr>}
              {entries.map((a) => (
                <tr key={a.id}>
                  <td>{when(a.created_at)}</td>
                  <td><strong>{a.actor}</strong></td>
                  <td><span className={"status " + (TONE[a.action] ?? "")}>{ACTION_TEXT[a.action] ?? a.action}</span></td>
                  <td className="num">{money(a.amount)}</td>
                  <td className="wrap muted">{a.details}</td>
                  <td><code>{a.run_id}</code></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}
