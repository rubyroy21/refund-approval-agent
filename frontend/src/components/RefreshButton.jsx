// RefreshButton.jsx - loads the newest data from the server when clicked.
// The page no longer asks the server every few seconds by itself; it loads once,
// again after every decision or new request, and whenever you press this button.
import { useState } from "react";
import Icon from "./Icon.jsx";

export default function RefreshButton({ onRefresh, updatedAt }) {
  const [busy, setBusy] = useState(false);

  async function click() {
    setBusy(true);
    await onRefresh();
    setBusy(false);
  }

  return (
    <div className="refresh">
      {updatedAt && (
        <span className="muted small">
          Updated {updatedAt.toLocaleTimeString("en-IN", { hour: "numeric", minute: "2-digit", second: "2-digit" })}
        </span>
      )}
      <button className="btn" onClick={click} disabled={busy}>
        <Icon name="refresh" size={18} /> {busy ? "Refreshing…" : "Refresh"}
      </button>
    </div>
  );
}
