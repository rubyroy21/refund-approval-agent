// App.jsx - the whole app: loads the data, shows the sidebar, and picks which page to show.
import { useCallback, useEffect, useState } from "react";
import { api } from "./api.js";
import { PAGES } from "./pages.js";
import Sidebar from "./components/Sidebar.jsx";
import Icon from "./components/Icon.jsx";
import QueuePage from "./components/QueuePage.jsx";
import NewRefundForm from "./components/NewRefundForm.jsx";
import RunsTable from "./components/RunsTable.jsx";
import AuditLog from "./components/AuditLog.jsx";
import OrdersTable from "./components/OrdersTable.jsx";
import AgentFlow from "./components/AgentFlow.jsx";

function pageFromAddress() {
  const id = window.location.hash.replace("#/", "");
  return PAGES.some((p) => p.id === id) ? id : "queue";
}

// The reviewer's name is remembered in this browser (nice-to-have; fine if it fails).
function loadReviewer() {
  try { return localStorage.getItem("reviewer") || ""; } catch { return ""; }
}
function saveReviewer(name) {
  try { localStorage.setItem("reviewer", name); } catch { /* ignore */ }
}
// Same idea for "is the sidebar collapsed?" ("1" = yes).
function loadCollapsed() {
  try { return localStorage.getItem("sidebarCollapsed") === "1"; } catch { return false; }
}
function saveCollapsed(value) {
  try { localStorage.setItem("sidebarCollapsed", value ? "1" : "0"); } catch { /* ignore */ }
}

export default function App() {
  const [page, setPage] = useState(pageFromAddress);
  const [menuOpen, setMenuOpen] = useState(false);   // the phone drawer
  const [collapsed, setCollapsed] = useState(loadCollapsed);   // icon-only sidebar (laptop screens)
  const [config, setConfig] = useState(null);
  const [stats, setStats] = useState(null);
  const [orders, setOrders] = useState([]);
  const [pending, setPending] = useState([]);
  const [runs, setRuns] = useState([]);
  const [audit, setAudit] = useState([]);
  const [reviewer, setReviewer] = useState(loadReviewer);
  const [error, setError] = useState("");

  // Follow the browser's back/forward buttons and sidebar links.
  useEffect(() => {
    const onChange = () => { setPage(pageFromAddress()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  // Fetch everything from the server at once.
  const refresh = useCallback(async () => {
    try {
      const [c, s, o, p, r, a] = await Promise.all([
        api.config(), api.stats(), api.orders(), api.pending(), api.allRefunds(), api.audit(),
      ]);
      setConfig(c); setStats(s); setOrders(o); setPending(p); setRuns(r); setAudit(a);
      setError("");
    } catch (err) {
      setError("Can't reach the server. Check that it is running; this page will update by itself.");
    }
  }, []);

  // Load once when the page opens, then every 5 seconds so new requests appear.
  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 5000);
    return () => clearInterval(timer);
  }, [refresh]);

  const closeMenu = useCallback(() => setMenuOpen(false), []);

  function toggleCollapsed() {
    setCollapsed((was) => { saveCollapsed(!was); return !was; });
  }

  function changeReviewer(name) {
    setReviewer(name);
    saveReviewer(name);
  }

  const threshold = config?.threshold ?? 100;

  return (
    <div className={"app" + (collapsed ? " sidebar-collapsed" : "")}>
      <Sidebar page={page} open={menuOpen} onClose={closeMenu} pendingCount={pending.length}
               collapsed={collapsed} onToggleCollapse={toggleCollapsed}
               reviewer={reviewer} onReviewerChange={changeReviewer}
               aiMode={config?.ai_mode} threshold={threshold} />

      <div className="content">
        {/* Only visible on phones: a slim bar with the Menu button */}
        <header className="mobile-bar">
          <button className="icon-button" onClick={() => setMenuOpen(true)}
                  aria-label="Open menu" aria-controls="sidebar" aria-expanded={menuOpen}>
            <Icon name="menu" size={22} />
          </button>
          <span className="mobile-title">{PAGES.find((p) => p.id === page)?.label}</span>
          {pending.length > 0 && page !== "queue" && (
            <a className="badge-link" href="#/queue">{pending.length} waiting</a>
          )}
        </header>

        <main>
          {/* Top row: the page title on the left, the main action and the reviewer on the right */}
          <div className="topbar">
            <h1>{PAGES.find((p) => p.id === page)?.label}</h1>
            <div className="top-actions">
              {page !== "new" && (
                <a className="btn primary" href="#/new"><Icon name="plus" size={18} /> New request</a>
              )}
              <span className="avatar large" title={reviewer ? `Reviewing as ${reviewer}` : "No reviewer name yet"}
                    aria-label={reviewer ? `Reviewing as ${reviewer}` : "No reviewer name yet"}>
                {reviewer.trim().charAt(0).toUpperCase() || "?"}
              </span>
            </div>
          </div>

          {error && <div className="banner error" role="alert">{error}</div>}

          {page === "queue" && (
            <QueuePage pending={pending} stats={stats} threshold={threshold} audit={audit}
                       reviewer={reviewer} onDone={refresh} />
          )}
          {page === "new" && <NewRefundForm orders={orders} threshold={threshold} onDone={refresh} />}
          {page === "refunds" && <RunsTable runs={runs} />}
          {page === "audit" && <AuditLog entries={audit} />}
          {page === "orders" && <OrdersTable orders={orders} threshold={threshold} />}
          {page === "how" && <AgentFlow threshold={threshold} />}
        </main>
      </div>
    </div>
  );
}
