// api.js - every call from the page to the FastAPI server lives here.

// ---------- Sign-in token ----------
// After a reviewer signs in, the server gives us a token. We keep it in this
// browser and send it with every request ("Authorization: Bearer <token>").
const TOKEN_KEY = "reviewerToken";

export function getToken() {
  try { return localStorage.getItem(TOKEN_KEY); } catch { return null; }
}
export function setToken(token) {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch { /* private browsing: the sign-in just won't be remembered */ }
}

// App.jsx tells us what to do when the server says "you are not signed in" (401),
// e.g. because the token expired: forget the token and show the sign-in page.
let onSignedOut = () => {};
export function whenSignedOut(callback) { onSignedOut = callback; }

async function request(path, options = {}) {
  const token = getToken();
  const response = await fetch(path, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
  });
  const data = await response.json().catch(() => null);

  if (response.status === 401 && token) {
    setToken(null);
    onSignedOut();
  }
  if (!response.ok) {
    // FastAPI sends errors as {"detail": "..."} or {"detail": [{msg: ...}, ...]}
    const detail = data?.detail;
    const message = typeof detail === "string" ? detail
      : Array.isArray(detail) ? detail.map((d) => d.msg).join("; ")
      : `Request failed (${response.status})`;
    throw new Error(message);
  }
  return data;
}

export const api = {
  // Sign-in
  login: (username, password) =>
    request("/login", { method: "POST", body: JSON.stringify({ username, password }) }),
  signup: (name, username, password) =>
    request("/signup", { method: "POST", body: JSON.stringify({ name, username, password }) }),
  me: () => request("/me"),

  // Public (no sign-in needed)
  config: () => request("/config"),
  refundStatus: (runId) => request(`/refunds/${encodeURIComponent(runId.trim())}/status`),

  // Reviewers only
  stats: () => request("/stats"),
  orders: () => request("/orders"),
  allRefunds: () => request("/refunds"),
  pending: () => request("/refunds/pending"),
  audit: () => request("/audit"),

  // POST /refunds  -> starts the agent
  createRefund: (orderId, reason, amount) =>
    request("/refunds", {
      method: "POST",
      body: JSON.stringify({ order_id: orderId, reason, amount }),
    }),

  // POST /refunds/{id}/decision  -> approve / edit / reject
  decide: (runId, decision) =>
    request(`/refunds/${encodeURIComponent(runId)}/decision`, {
      method: "POST",
      body: JSON.stringify(decision),
    }),
};

// ---------- Formatting helpers ----------

// Indian rupees with Indian digit grouping: ₹54,990  ₹12,34,567  ₹26.70
export function money(n) {
  if (n == null) return "–";
  const value = Number(n);
  const hasPaise = Math.round(value * 100) % 100 !== 0;
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    minimumFractionDigits: hasPaise ? 2 : 0,
    maximumFractionDigits: 2,
  }).format(value);
}

// e.g. "2 Dec 2026, 12:28 pm"
export function when(iso) {
  if (!iso) return "–";
  return new Date(iso).toLocaleString("en-IN", {
    day: "numeric", month: "short", year: "numeric", hour: "numeric", minute: "2-digit",
  });
}
