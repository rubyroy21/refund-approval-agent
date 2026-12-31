// QueuePage.jsx - the home page: the totals, then the refunds waiting for a decision.
import { useState } from "react";
import { money } from "../api.js";
import Icon from "./Icon.jsx";
import PendingRefunds from "./PendingRefunds.jsx";
import RefreshButton from "./RefreshButton.jsx";

export default function QueuePage({ pending, stats, threshold, username, onDone, updatedAt }) {
  const [notice, setNotice] = useState("");   // what just happened, e.g. "Approved ₹2,999 for ..."

  function decided(text) {
    setNotice(text);
    onDone();               // reload the data; the card leaves the queue
  }

  return (
    <>
      <div className="page-head with-action">
        <div>
          <h1>Review queue</h1>
          <p>Refunds above {money(threshold)} wait here until someone approves, edits or rejects them.</p>
        </div>
        <div className="head-actions">
          <RefreshButton onRefresh={onDone} updatedAt={updatedAt} />
          <a className="btn primary" href="#/new"><Icon name="plus" size={18} /> New request</a>
        </div>
      </div>

      {/* Three total cards, each with a coloured icon */}
      <dl className="kpis">
        <div className="kpi">
          <span className="kpi-icon amber"><Icon name="inbox" size={22} /></span>
          <div><dt>Waiting for a decision</dt><dd>{stats?.pending ?? "–"}</dd></div>
        </div>
        <div className="kpi">
          <span className="kpi-icon blue"><Icon name="list" size={22} /></span>
          <div><dt>Refunds paid</dt><dd>{stats?.paid_count ?? "–"}</dd></div>
        </div>
        <div className="kpi">
          <span className="kpi-icon green"><Icon name="rupee" size={22} /></span>
          <div><dt>Total refunded</dt><dd>{stats ? money(stats.paid_total) : "–"}</dd></div>
        </div>
      </dl>

      {notice && (
        <div className="banner ok" role="status">
          {notice} Saved under your name in the <a href="#/audit">audit log</a>.
        </div>
      )}

      {pending.length > 0 && (
        <h2 className="section-title">Waiting for your decision <span className="badge">{pending.length}</span></h2>
      )}
      <PendingRefunds pending={pending} username={username} onDecided={decided} />
    </>
  );
}
