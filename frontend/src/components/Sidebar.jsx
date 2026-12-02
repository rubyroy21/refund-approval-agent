// Sidebar.jsx - the red "ledger spine" on the left: app name, page links,
// and at the bottom the reviewer's name, the AI mode and the threshold.
// On phones it is hidden behind a Menu button and slides in as a drawer.
import { useEffect } from "react";
import { money } from "../api.js";
import { PAGE_GROUPS } from "../pages.js";
import Icon from "./Icon.jsx";

export default function Sidebar({ page, open, onClose, pendingCount, reviewer, onReviewerChange, aiMode, threshold }) {
  // Close the drawer with the Escape key.
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  return (
    <>
      <div className={"backdrop" + (open ? " show" : "")} onClick={onClose} aria-hidden="true" />

      <aside id="sidebar" className={"sidebar" + (open ? " open" : "")} aria-label="Main navigation">
        <div className="sidebar-top">
          <a className="brand" href="#/queue" onClick={onClose}>
            <span className="brand-mark" aria-hidden="true">₹</span>
            <span className="brand-text">
              <span className="brand-name">Refund Desk</span>
              <span className="brand-sub">Refund approvals</span>
            </span>
          </a>
          <button className="icon-button close-drawer" onClick={onClose} aria-label="Close menu">
            <Icon name="close" />
          </button>
        </div>

        <nav className="side-nav">
          {PAGE_GROUPS.map((group) => (
            <div className="nav-group" key={group.label}>
              <p className="nav-group-label">{group.label}</p>
              {group.pages.map((p) => (
                <a key={p.id} href={`#/${p.id}`} onClick={onClose}
                   className={"nav-link" + (page === p.id ? " active" : "")}
                   aria-current={page === p.id ? "page" : undefined}>
                  <Icon name={p.icon} />
                  <span>{p.label}</span>
                  {p.id === "queue" && pendingCount > 0 && (
                    <span className="badge" aria-label={`${pendingCount} waiting`}>{pendingCount}</span>
                  )}
                </a>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-foot">
          <label className="reviewer">
            <span>You are reviewing as</span>
            <input value={reviewer} onChange={(e) => onReviewerChange(e.target.value)}
                   placeholder="Type your name" maxLength={100} />
          </label>
          <dl className="side-facts">
            <div><dt>Needs review above</dt><dd>{money(threshold)}</dd></div>
            <div><dt>Decisions drafted by</dt><dd>{aiMode ?? "…"}</dd></div>
          </dl>
        </div>
      </aside>
    </>
  );
}
