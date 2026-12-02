// QueuePage.jsx - the home page: the totals, then the refunds waiting for a decision.
import { money } from "../api.js";
import Icon from "./Icon.jsx";
import PendingRefunds from "./PendingRefunds.jsx";

export default function QueuePage({ pending, stats, threshold, reviewer, onDone }) {
  return (
    <>
      <div className="page-head with-action">
        <div>
          <h1>Review queue</h1>
          <p>Refunds above {money(threshold)} wait here until someone approves, edits or rejects them.</p>
        </div>
        <a className="btn primary" href="#/new"><Icon name="plus" size={18} /> New request</a>
      </div>

      <dl className="ledger-strip">
        <div><dt>Waiting for a decision</dt><dd className="figure marigold">{stats?.pending ?? "–"}</dd></div>
        <div><dt>Refunds paid</dt><dd className="figure">{stats?.paid_count ?? "–"}</dd></div>
        <div><dt>Total refunded</dt><dd className="figure leaf">{stats ? money(stats.paid_total) : "–"}</dd></div>
      </dl>

      <PendingRefunds pending={pending} reviewer={reviewer} onDone={onDone} />
    </>
  );
}
