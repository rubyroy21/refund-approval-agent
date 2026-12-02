// QueuePage.jsx - the home page, laid out like a dashboard:
//   left:  an "Overview" card with the totals, then the refunds waiting for a decision
//   right: the latest steps from the audit log (who did what, and when)
import { money, when } from "../api.js";
import { ACTION_TEXT } from "./AuditLog.jsx";
import Icon from "./Icon.jsx";
import PendingRefunds from "./PendingRefunds.jsx";

export default function QueuePage({ pending, stats, threshold, audit, reviewer, onDone }) {
  return (
    <>
      <div className="page-head">
        <p>Refunds above {money(threshold)} wait here until someone approves, edits or rejects them.</p>
      </div>

      <div className="dashboard">
        <div className="dash-main">
          <section className="panel">
            <h2 className="card-title">Overview</h2>
            {/* Three tiles. The first one is raised, like the reference design. */}
            <dl className="tiles">
              <div className="tile raised">
                <dt><Icon name="inbox" size={18} /> Waiting for a decision</dt>
                <dd className="big-number">{stats?.pending ?? "–"}</dd>
                <dd className="tile-note">above {money(threshold)}, need a reviewer</dd>
              </div>
              <div className="tile">
                <dt><Icon name="list" size={18} /> Refunds paid</dt>
                <dd className="big-number">{stats?.paid_count ?? "–"}</dd>
                <dd className="tile-note">since the demo started</dd>
              </div>
              <div className="tile">
                <dt><Icon name="rupee" size={18} /> Total refunded</dt>
                <dd className="big-number">{stats ? money(stats.paid_total) : "–"}</dd>
                <dd className="tile-note">paid back to customers</dd>
              </div>
            </dl>
          </section>

          <h2 className="section-title">
            Waiting for you {pending.length > 0 && <span className="count">{pending.length}</span>}
          </h2>
          <PendingRefunds pending={pending} reviewer={reviewer} onDone={onDone} />
        </div>

        <aside className="panel activity" aria-label="Latest activity">
          <h2 className="card-title">Latest activity</h2>
          {audit.length === 0 && <p className="muted">Nothing has happened yet.</p>}
          <ul className="activity-list">
            {audit.slice(0, 7).map((a) => (
              <li key={a.id}>
                <span className="avatar" aria-hidden="true">{a.actor.charAt(0).toUpperCase()}</span>
                <div className="activity-text">
                  <p><strong>{a.actor}</strong> <span className="muted">{(ACTION_TEXT[a.action] ?? a.action).toLowerCase()}</span></p>
                  <p className="activity-time">{when(a.created_at)}</p>
                </div>
                {a.amount != null && <span className="activity-amount">{money(a.amount)}</span>}
              </li>
            ))}
          </ul>
          <a className="btn outline block" href="#/audit">Full audit log</a>
        </aside>
      </div>
    </>
  );
}
