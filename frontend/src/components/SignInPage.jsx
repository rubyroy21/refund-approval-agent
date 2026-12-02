// SignInPage.jsx - reviewers sign in here (calls POST /login).
// Accounts are set by the person running the server, in the REVIEWERS setting in .env.
//
// Layout: one big card on a grey page.
//   left  (white): logo, the sign-in form, a link for customers
//   right (blue):  a headline and a tilted tablet showing a preview of the review queue
// On phones the blue half is hidden, so only the form shows.
import { useState } from "react";
import { api, money, setToken } from "../api.js";
import Icon from "./Icon.jsx";
import AppPreview from "./AppPreview.jsx";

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
    <div className="login-page">
      <div className="login-card">
        {/* ---------- Left: the form ---------- */}
        <div className="login-form-side">
          <a className="brand dark" href="#/request">
            <span className="brand-mark" aria-hidden="true">₹</span>
            <span className="brand-name">Refund Desk</span>
          </a>

          <div className="login-form-wrap">
            <h1>Sign in to review refunds</h1>
            <p className="muted">Use the username and password the app owner gave you.</p>

            {config && !config.reviewers_configured && (
              <div className="banner warn">
                No reviewer accounts are set up yet. Add a <code>REVIEWERS</code> line to the server's <code>.env</code> file
                (see <code>.env.example</code>), then restart the server.
              </div>
            )}

            <form className="stack" onSubmit={submit}>
              <label>Username
                <span className="field-with-icon">
                  <Icon name="user" size={18} />
                  <input value={username} onChange={(e) => setUsername(e.target.value)} placeholder="Enter your username"
                         autoComplete="username" autoCapitalize="none" spellCheck={false} autoFocus required maxLength={100} />
                </span>
              </label>
              <label>Password
                <span className="field-with-icon">
                  <Icon name="lock" size={18} />
                  <input type={showPassword ? "text" : "password"} value={password} placeholder="Enter your password"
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
          </div>

          <p className="login-foot">
            Not a reviewer? <a href="#/request">Ask for a refund</a> instead.
          </p>
        </div>

        {/* ---------- Right: blue panel with the app preview ---------- */}
        <div className="login-showcase" aria-hidden="true">
          <h2>Refunds above {money(threshold)} wait for a person.</h2>
          <p>The agent pays small refunds on its own. You approve, edit or reject the rest, and every decision is saved under your name.</p>
          <AppPreview />
        </div>
      </div>
    </div>
  );
}
