// SignInPage.jsx - reviewers sign in here (calls POST /login).
// Accounts are set by the person running the server, in the REVIEWERS setting in .env.
//
// Layout: one card with two halves.
//   left  (matte black): what reviewers do, with a small preview of a waiting refund
//   right (white):       the sign-in form
// On phones the left half is hidden, so only the form shows.
import { useState } from "react";
import { api, money, setToken } from "../api.js";
import Icon from "./Icon.jsx";

// Server messages turned into words a reviewer understands.
function friendlyError(message) {
  if (message === "Not Found") return "The server doesn't know about sign-in yet. Restart it so it runs the latest code.";
  if (message.startsWith("Failed to fetch")) return "Can't reach the server. Check that it is running.";
  return message;
}

export default function SignInPage({ config, onSignedIn }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const threshold = config?.threshold ?? 100;

  async function submit(event) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      const { token, ...account } = await api.login(username, password);
      setToken(token);          // remember the sign-in in this browser
      onSignedIn(account);      // App.jsx switches to the reviewer pages
    } catch (err) {
      setError(friendlyError(err.message));
      setBusy(false);
    }
  }

  return (
    <section className="auth-split">
      {/* Left: what this is for */}
      <div className="auth-side">
        <h2>Refunds above {money(threshold)} wait for you</h2>
        <p>The agent pays small refunds on its own. Bigger ones stop here until a reviewer decides.</p>

        {/* A small, static example of what you will see in the queue */}
        <div className="auth-preview" aria-hidden="true">
          <div className="auth-preview-top">
            <span className="status marigold">Needs review</span>
            <span className="auth-preview-order">Order 1004</span>
          </div>
          <strong>Laptop, screen defective</strong>
          <div className="auth-preview-amount">{money(54990)}</div>
          <div className="auth-preview-actions">
            <span className="auth-fake-btn primary">Approve</span>
            <span className="auth-fake-btn">Edit</span>
            <span className="auth-fake-btn">Reject</span>
          </div>
        </div>

        <ul className="auth-points">
          <li><Icon name="check" size={16} /> Approve, change the amount, or reject</li>
          <li><Icon name="shield" size={16} /> Every decision is saved under your name</li>
          <li><Icon name="lock" size={16} /> You can't decide a refund you entered yourself</li>
        </ul>
      </div>

      {/* Right: the form */}
      <div className="auth-main">
        <span className="auth-icon"><Icon name="lock" size={22} /></span>
        <h1>Reviewer sign in</h1>
        <p className="muted">Use the username and password the app owner gave you.</p>

        {config && !config.reviewers_configured && (
          <div className="banner warn">
            No reviewer accounts are set up yet. Add a <code>REVIEWERS</code> line to the server's <code>.env</code> file
            (see <code>.env.example</code>), then restart the server.
          </div>
        )}

        <form className="stack" onSubmit={submit}>
          <label>Username
            <input value={username} onChange={(e) => setUsername(e.target.value)} placeholder="For example priya"
                   autoComplete="username" autoCapitalize="none" spellCheck={false} autoFocus required maxLength={100} />
          </label>
          <label>Password
            <span className="password-field">
              <input type={showPassword ? "text" : "password"} value={password}
                     onChange={(e) => setPassword(e.target.value)}
                     autoComplete="current-password" required maxLength={200} />
              <button type="button" className="password-toggle" onClick={() => setShowPassword((s) => !s)}
                      aria-label={showPassword ? "Hide password" : "Show password"} aria-pressed={showPassword}>
                <Icon name={showPassword ? "eyeOff" : "eye"} size={18} />
              </button>
            </span>
          </label>
          {error && <div className="banner error" role="alert">{error}</div>}
          <button className="btn primary big" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
        </form>

        <p className="auth-foot muted small">
          Not a reviewer? <a href="#/request">Ask for a refund</a> instead.
        </p>
      </div>
    </section>
  );
}
