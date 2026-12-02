// Sidebar.jsx - the matte black bar on the left: app name, page links,
// and at the bottom the reviewer's name, the AI mode and the threshold.
//
// Two extra modes:
//   - Collapsed (laptop screens): the "Collapse sidebar" button shrinks it to a
//     slim strip of icons. Hover an icon to see its name. App.jsx remembers the choice.
//   - Drawer (phones): it is hidden behind a Menu button and slides in.
import { useEffect } from "react";
import { money } from "../api.js";
import { PAGE_GROUPS } from "../pages.js";
import Icon from "./Icon.jsx";

export default function Sidebar({ page, open, onClose, collapsed, onToggleCollapse, pendingCount,
                                  reviewer, onReviewerChange, aiMode, threshold }) {
  // Close the drawer with the Escape key.
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const classes = "sidebar" + (open ? " open" : "") + (collapsed ? " collapsed" : "");

  return (
    <>
      <div className={"backdrop" + (open ? " show" : "")} onClick={onClose} aria-hidden="true" />

      <aside id="sidebar" className={classes} aria-label="Main navigation">
        <div className="sidebar-top">
          <a className="brand" href="#/queue" onClick={onClose} title={collapsed ? "Refund Desk" : undefined}>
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
                   aria-current={page === p.id ? "page" : undefined}
                   title={collapsed ? p.label : undefined}>
                  <Icon name={p.icon} />
                  <span className="nav-label">{p.label}</span>
                  {p.id === "queue" && pendingCount > 0 && (
                    <span className="badge" aria-label={`${pendingCount} waiting`}>{pendingCount}</span>
                  )}
                </a>
              ))}
            </div>
          ))}
        </nav>

        <div className="sidebar-foot">
          {/* Collapsed: no room for the name box, so the reviewer's first letter is shown
              instead. Clicking it opens the sidebar again so the name can be changed.
              (CSS decides which one is visible, so the phone drawer always gets the full box.) */}
          {collapsed && (
            <button className="reviewer-avatar" onClick={onToggleCollapse}
                    title={reviewer ? `Reviewing as ${reviewer}` : "Add your reviewer name"}
                    aria-label={reviewer ? `Reviewing as ${reviewer}. Expand sidebar to change` : "Expand sidebar to add your reviewer name"}>
              {reviewer.trim().charAt(0).toUpperCase() || "?"}
            </button>
          )}
          <label className="reviewer">
            <span>You are reviewing as</span>
            <input value={reviewer} onChange={(e) => onReviewerChange(e.target.value)}
                   placeholder="Type your name" maxLength={100} />
          </label>
          <dl className="side-facts">
            <div><dt>Needs review above</dt><dd>{money(threshold)}</dd></div>
            <div><dt>Decisions drafted by</dt><dd>{aiMode ?? "…"}</dd></div>
          </dl>

          <button className="collapse-toggle" onClick={onToggleCollapse} aria-expanded={!collapsed}
                  aria-controls="sidebar" aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
                  title={collapsed ? "Expand sidebar" : undefined}>
            <Icon name={collapsed ? "expand" : "collapse"} />
            <span className="nav-label">Collapse sidebar</span>
          </button>
        </div>
      </aside>
    </>
  );
}
