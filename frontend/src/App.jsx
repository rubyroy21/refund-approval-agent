// App.jsx - the whole app.
//   Not signed in -> the public site: customers ask for a refund, reviewers sign in.
//   Signed in     -> the reviewer pages, with the sidebar.
import { useCallback, useEffect, useState } from "react";
import { api, getToken, setToken, whenSignedOut } from "./api.js";
import { PAGES } from "./pages.js";
import Sidebar from "./components/Sidebar.jsx";
import Icon from "./components/Icon.jsx";
import PublicSite from "./components/PublicSite.jsx";
import QueuePage from "./components/QueuePage.jsx";
import NewRefundForm from "./components/NewRefundForm.jsx";
import RunsTable from "./components/RunsTable.jsx";
import AuditLog from "./components/AuditLog.jsx";
import OrdersTable from "./components/OrdersTable.jsx";
import AgentFlow from "./components/AgentFlow.jsx";

// The part after "#/" in the address, e.g. "queue" for http://localhost:8000/#/queue
function hashPage() {
  return window.location.hash.replace("#/", "");
}

// "Is the sidebar collapsed?" is remembered in this browser ("1" = yes).
function loadCollapsed() {
  try { return localStorage.getItem("sidebarCollapsed") === "1"; } catch { return false; }
}
function saveCollapsed(value) {
  try { localStorage.setItem("sidebarCollapsed", value ? "1" : "0"); } catch { /* ignore */ }
}

export default function App() {
  const [hash, setHash] = useState(hashPage);
  const [user, setUser] = useState(null);                 // the signed-in reviewer, or null
  const [checking, setChecking] = useState(Boolean(getToken()));   // checking a saved sign-in
  const [menuOpen, setMenuOpen] = useState(false);        // the phone drawer
  const [collapsed, setCollapsed] = useState(loadCollapsed);
  const [config, setConfig] = useState(null);
  const [stats, setStats] = useState(null);
  const [orders, setOrders] = useState([]);
  const [pending, setPending] = useState([]);
  const [runs, setRuns] = useState([]);
  const [audit, setAudit] = useState([]);
  const [error, setError] = useState("");
  const [updatedAt, setUpdatedAt] = useState(null);       // when the data was last loaded

  // Follow the browser's back/forward buttons and the links.
  useEffect(() => {
    const onChange = () => { setHash(hashPage()); window.scrollTo(0, 0); };
    window.addEventListener("hashchange", onChange);
    return () => window.removeEventListener("hashchange", onChange);
  }, []);

  // The public settings (threshold, AI mode) are needed by everyone.
  useEffect(() => { api.config().then(setConfig).catch(() => {}); }, []);

  // If this browser has a saved sign-in, ask the server whether it is still valid.
  useEffect(() => {
    whenSignedOut(() => setUser(null));   // e.g. the token expired
    if (!getToken()) return;
    api.me().then(setUser).catch(() => setToken(null)).finally(() => setChecking(false));
  }, []);

  // Fetch everything the reviewer pages show (needs a sign-in).
  const refresh = useCallback(async () => {
    try {
      const [s, o, p, r, a] = await Promise.all([
        api.stats(), api.orders(), api.pending(), api.allRefunds(), api.audit(),
      ]);
      setStats(s); setOrders(o); setPending(p); setRuns(r); setAudit(a);
      setError("");
      setUpdatedAt(new Date());
    } catch (err) {
      setError("Can't reach the server. Check that it is running, then press Refresh.");
    }
  }, []);

  // Load the data once after signing in. After that it is reloaded only when it can
  // have changed: after a decision, after a new request, or when you press Refresh.
  useEffect(() => { if (user) refresh(); }, [user, refresh]);

  const closeMenu = useCallback(() => setMenuOpen(false), []);

  function toggleCollapsed() {
    setCollapsed((was) => { saveCollapsed(!was); return !was; });
  }

  function signedIn(account) {
    setUser(account);
    window.location.hash = "#/queue";
  }

  function signOut() {
    setToken(null);
    setUser(null);
    setMenuOpen(false);
    window.location.hash = "#/login";
  }

  if (checking) return null;   // a moment while we check a saved sign-in

  // ---------- Not signed in: the public site ----------
  if (!user) {
    // A reviewer page (or #/login) shows the sign-in page; anything else is the customer page.
    const wantsReviewerPage = hash === "login" || PAGES.some((p) => p.id === hash);
    const publicPage = wantsReviewerPage ? "login" : "request";
    return <PublicSite page={publicPage} config={config} onSignedIn={signedIn} />;
  }

  // ---------- Signed in: the reviewer pages ----------
  const page = PAGES.some((p) => p.id === hash) ? hash : "queue";
  const threshold = config?.threshold ?? 100;

  return (
    <div className={"app" + (collapsed ? " sidebar-collapsed" : "")}>
      <Sidebar page={page} open={menuOpen} onClose={closeMenu} pendingCount={pending.length}
               collapsed={collapsed} onToggleCollapse={toggleCollapsed}
               user={user} onSignOut={signOut}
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
          {error && <div className="banner error" role="alert">{error}</div>}

          {page === "queue" && (
            <QueuePage pending={pending} stats={stats} threshold={threshold}
                       username={user.username} onDone={refresh} updatedAt={updatedAt} />
          )}
          {page === "new" && <NewRefundForm orders={orders} threshold={threshold} onDone={refresh} />}
          {page === "refunds" && <RunsTable runs={runs} onRefresh={refresh} updatedAt={updatedAt} />}
          {page === "audit" && <AuditLog entries={audit} onRefresh={refresh} updatedAt={updatedAt} />}
          {page === "orders" && <OrdersTable orders={orders} threshold={threshold} />}
          {page === "how" && <AgentFlow threshold={threshold} />}
        </main>
      </div>
    </div>
  );
}
