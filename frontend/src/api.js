// api.js - every call from the page to the FastAPI server lives here.

async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  const data = await response.json().catch(() => null);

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
  config: () => request("/config"),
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
